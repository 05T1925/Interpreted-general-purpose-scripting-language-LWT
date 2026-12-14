"""Offline, read-only LWT walkthrough. Run without arguments for the slide menu."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOG = '-m lwt app/log_report.lwt -- app/fixtures/sample.log'
CASE = 'dict-display-insertion-order'


def snippet(path: str, first: int, last: int) -> None:
    lines = (ROOT / path).read_text(encoding='utf-8').splitlines()
    print(f'\n{path}  [{first}:{last}]')
    for n in range(first, last + 1):
        print(f'{n:3}  {lines[n-1]}')


def run(cmd: str, *, stdin: bytes = b'', code: int = 0, tail: int = 0) -> bytes:
    launcher = 'py -3.13' if os.name == 'nt' and sys.version_info[:2] == (3, 13) else 'python'
    print('\n>', launcher, cmd, flush=True)
    result = subprocess.run([sys.executable, '-X', 'utf8', *cmd.split()], cwd=ROOT,
                            input=stdin, capture_output=True, timeout=45)
    out = result.stdout.decode('utf-8')
    if out:
        print('\n'.join(out.splitlines()[-tail:]) if tail else out.rstrip())
    if result.stderr:
        print(result.stderr.decode('utf-8', errors='replace').rstrip())
    if result.returncode != code or (not code and result.stderr):
        raise RuntimeError(f'退出码 {result.returncode}（预期 {code}），请检查上面的诊断。')
    return result.stdout


def hello() -> None:
    snippet('examples/guide/hello.lwt', 2, 5)
    if run('-m lwt examples/guide/hello.lwt').splitlines() != [b'hello, LWT', b'42']:
        raise RuntimeError('输出与示例不一致')


def selftest() -> None:
    snippet('tests/selftest/lwt_selftest.lwt', 21, 29)
    snippet('tests/selftest/lwt_selftest.lwt', 35, 36)
    print('\n基本输入测试：向标准输入传入一行 42。')
    output = run('-m lwt tests/selftest/lwt_selftest.lwt', stdin=b'42\n')
    if output.count(b'[PASS]') != 38 or b'[FAIL]' in output or not output.rstrip().endswith('38/38 全部通过'.encode()):
        raise RuntimeError('原生自测未达到预期，请核对逐项输出。')


def example_case() -> None:
    path = 'tests/cases/dict-maps/' + CASE
    snippet(path + '.lwt', 1, 2)
    snippet(path + '.json', 15, 19)
    run('tools/run_tests.py --case ' + CASE)


def perf() -> None:
    print('\n这里只核对两份程序输出。耗时中位数见 reports/performance.md 第 42 行起。')
    lwt = run('-m lwt bench/arithmetic.lwt -- 5000')
    python = run('bench/arithmetic.py 5000')
    if lwt != python or lwt.strip() != b'5000|12502500':
        raise RuntimeError('两侧结果与求和预期不一致。')
    print('两边输出逐字节一致。')


def excerpt(path: str, anchor: str, count: int = 1) -> None:
    lines = (ROOT / path).read_text(encoding='utf-8').splitlines()
    start = next((i for i, line in enumerate(lines, 1) if anchor in line), None)
    if start is None or start + count - 1 > len(lines):
        raise RuntimeError(f'{path} 缺少预期片段：{anchor}')
    snippet(path, start, start + count - 1)


def guides() -> None:
    excerpt('docs/language-spec.md', '姓名拼音首字母')
    excerpt('docs/developer-guide.md', '分支和循环片段', 12)
    excerpt('.agents/skills/lwt-app/SKILL.md', '先运行静态检查', 7)
    excerpt('docs/agent-dev-log.md', '**Skill 使用方式：**')
    run('-m lwt --check app/log_report.lwt')


def logs() -> None:
    snippet('app/fixtures/sample.log', 1, 7)
    run('tools/count_lwt_lines.py app/log_report.lwt')
    before = run(LOG)
    after = run(LOG + ' --level WARN --keyword retry --top 2')
    for data, count in ((before, 6), (after, 1)):
        for line in ('Total lines: 7', 'Valid records: 6', 'Malformed lines: 1', f'Matched records: {count}'):
            if line.encode() not in data.splitlines():
                raise RuntimeError('实际输出不含预期行：' + line)
    if b'|WARN|cache|retry scheduled' not in after:
        raise RuntimeError('未找到目标告警。')


def game() -> None:
    print('\n固定地图和游戏种子。只展示最后两行，摘要取自完整标准输出。')
    table = []
    for mode in ('barrier', 'eager'):
        results = []
        for policy in ('fifo', 'random:1'):
            data = run(f'-m lwt --schedule={policy} app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 60 --mode {mode}', tail=2)
            end = next((s for s in data.decode().splitlines() if s.startswith('END|ticks|60|')), None)
            if not end:
                raise RuntimeError('未收到完整的 60 帧终局。')
            score = end.split('|')[3]
            table.append((mode, policy, score, hashlib.sha256(data).hexdigest()[:12]))
            results.append((data, score))
        if mode == 'barrier' and results[0][0] != results[1][0]:
            raise RuntimeError('统一结算在两种调度下的输出不同。')
        if mode == 'eager' and results[0][1] == results[1][1]:
            raise RuntimeError('本次没有复现即时结算的比分差异。')
    print('\nmode       schedule     score        stdout SHA-256')
    for mode, policy, score, digest in table:
        print(f'{mode:10} {policy:12} {score:12} {digest}')


def error_demo() -> None:
    snippet('examples/language_lab/division_by_zero.lwt', 1, 2)
    print('预期：在第 2 行第 8 列报告除零，退出码 3。')
    run('-m lwt examples/language_lab/division_by_zero.lwt', code=3)
    print('实际退出码：3。')


ACTIONS = {'2': hello, '3': selftest, '4': perf, '5': guides, '6': logs, '7': game,
           'b': example_case, 'e': error_demo}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pages', nargs='*', help='2 3 4 5 6 7, b (one black box), e (negative example)')
    parser.add_argument('--all-tests', action='store_true', help='Run native and full black-box suites')
    args = parser.parse_args()
    if args.all_tests:
        selftest()
        sys.stdout.flush()  # Keep the native summary before child output even in a pipe.
        return subprocess.call([sys.executable, '-X', 'utf8', 'tools/run_tests.py'], cwd=ROOT)
    if args.pages:
        for page in args.pages:
            if page not in ACTIONS:
                parser.error('可选：2 3 4 5 6 7 b e')
            ACTIONS[page]()
        return 0
    print('LWT 现场演示  |  按回车顺着看，输入页码直接跳转。')
    current = 2
    while True:
        print('\n2 语言   3 原生测试   4 性能对照   5 指南   6 日志   7 金矿')
        print('B 单个黑盒   E 除零诊断   Q 退出')
        choice = input(f'选择 [回车 = {current}]：').strip().lower() or str(current)
        if choice == 'q':
            return 0
        if choice not in ACTIONS:
            continue
        try:
            ACTIONS[choice]()
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            print('这一项未完成：', exc)
            continue
        if choice.isdigit():
            current = 2 if choice == '7' else int(choice) + 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print('演示未完成：', exc, file=sys.stderr)
        raise SystemExit(1)
    except (EOFError, KeyboardInterrupt):
        raise SystemExit(130)
