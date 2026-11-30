# S60 宿主条件对照：如何读这三份证据

三份都由 `python tools/fuzz_lwt.py --host --cases 0 --seed 1 --timeout 10` 生成：27 个固定程序（5 个长时间运行或大量输出的程序 + 11 类病态程序各取 10、300 两个深度），每个程序在“模拟 Ctrl+C”与“启动即关闭标准输出”两种条件下各跑一次（3 个永不自行结束的程序只跑中断条件），共 51 次运行。Python 3.13.7，Windows。

| 目录 | 解释器 | 生成时的工具版本 | 崩溃签名 |
|---|---|---|---:|
| `current/` | 本分支（S60 修复后） | 最终版 | 0 |
| `s59/` | `3364bb2`（S59 最后一个提交） | 第一版 | 3 |
| `v0.3.0/` | `75eb80c`（`main`） | 第一版 | 4（其中 1 个是工具假象，见下） |

旧版本一侧的做法与 S59 相同：`git archive REV` 导出到系统临时目录，放入当前的 `fuzz_lwt.py`，用 `--corpus-root` 指向本仓库。

**第一版与最终版的唯一差别**：第一版在“关闭输出”条件下先等进程结束、再读 stderr。v0.3.0 对深嵌套源码会打印几百 KB 的 traceback（S58 修复的缺陷），子进程写满 stderr 管道后阻塞，工具又在等它结束，于是被误判为挂起。最终版改为边等边读（`communicate`）；`tools/fuzz_lwt.py` 中 `run_closed_output` 的注释与 S60 报告 §3.3 记录了这一点，用一个只往 stderr 写 300 KB 的子进程即可复现假象，不需要运行旧版本。

因此 `v0.3.0/` 中的 `host-closed:hang`（`pathological:parens:300`，以及 `closed CRASH:hang` 计数 9）**不是 v0.3.0 的缺陷**，不计入对照结论。另外三个签名（`host-interrupt:traceback`、`host-interrupt:hang`、`host-closed:traceback`）在 `s59/` 中同样出现，且 `s59/` 不产生大段 traceback，不受此假象影响。

在旧版本副本上重新运行这组命令时被本机 Agent 沙箱的安全策略拦截，所以 `s59/` 与 `v0.3.0/` 没有用最终版工具重跑；本人可在自己的终端按上面的做法复现。
