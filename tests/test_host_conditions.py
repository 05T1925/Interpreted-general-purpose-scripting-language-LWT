"""S60: host conditions end a run with one diagnostic line, never a traceback.

Spec section 7 forbids leaking a Python traceback. S58 covered what the
*source* can do to the host (deep nesting, many live tasks); this file covers
what the *environment* does to a running program:

* the user presses Ctrl+C (``KeyboardInterrupt`` in the main thread);
* the reader of standard output goes away (``python -m lwt p.lwt | head -1``).

Up to S59 an interrupted sequential loop printed a traceback and exited with
the host's own code, and an interrupt while the main task waited for a busy
or yielding task hung forever: ``Scheduler.close()`` joined a thread that
never reached a scheduling point. A closed standard output printed an
``OSError`` traceback (main task) or the misleading ``internal task
failure`` (spawned task).

Ctrl+C is simulated with ``_thread.interrupt_main()``, which runs the same
SIGINT handling as a console Ctrl+C. Every program runs through the public
CLI in a subprocess with a timeout, so a regression shows up as a failure,
not as a hung test run. Programs live in a temporary folder outside the
repository.
"""

from __future__ import annotations

import io
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from lwt.errors import LwtError
from lwt.lexer import scan
from lwt.parser import parse
from lwt.runtime import execute

REPO_ROOT = Path(__file__).resolve().parents[1]
INTERRUPT_AFTER = 1.0
DEADLINE = 25.0

# Runs ``python -m lwt ARGS`` exactly like the real entry point, after
# arranging a simulated Ctrl+C. The timer is a daemon so it can never fire
# during interpreter shutdown of a program that already ended.
WRAPPER = (
    "import runpy, sys, threading, _thread\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "timer = threading.Timer(float(sys.argv[2]), _thread.interrupt_main)\n"
    "timer.daemon = True\n"
    "timer.start()\n"
    "sys.argv = ['lwt'] + sys.argv[3:]\n"
    "runpy.run_module('lwt', run_name='__main__', alter_sys=True)\n"
)

BUSY_SEQUENTIAL = "let i = 0;\nwhile (true) {\n    i = i + 1;\n}\n"
BUSY_TASK = (
    "fn spin() {\n    let i = 0;\n    while (true) {\n        i = i + 1;\n    }\n    return i;\n}\n"
    "let t = spawn spin();\nemit join(t);\n"
)
YIELDING_TASKS = (
    "fn spin() {\n    let i = 0;\n    while (true) {\n        i = i + 1;\n        yield();\n    }\n    return i;\n}\n"
    "let tasks = [];\nlet k = 0;\nwhile (k < 20) {\n    push(tasks, spawn spin());\n    k = k + 1;\n}\n"
    "each (t in tasks) {\n    join(t);\n}\n"
)
MANY_LINES = "let i = 0;\nwhile (i < 200000) {\n    emit i;\n    i = i + 1;\n}\n"
MANY_LINES_IN_TASK = (
    "fn lines(n) {\n    let i = 0;\n    while (i < n) {\n        emit i;\n        i = i + 1;\n    }\n    return 0;\n}\n"
    "let t = spawn lines(200000);\nemit join(t);\n"
)
WRITE_FAILURE = re.compile(r":\d+:\d+: RuntimeError: could not write standard output$")


def _clean(stderr: str) -> str:
    return stderr.replace("\r\n", "\n")


class _Programs(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory(prefix="lwt-host-")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def program(self, name: str, source: str) -> str:
        path = self.folder / name
        path.write_text(source, encoding="utf-8", newline="\n")
        return str(path)

    def interrupted(self, *cli_args: str, stdin: bytes = b"") -> tuple[int, str, str, float]:
        started = time.perf_counter()
        try:
            result = subprocess.run(
                [sys.executable, "-c", WRAPPER, str(REPO_ROOT), str(INTERRUPT_AFTER), *cli_args],
                cwd=REPO_ROOT, input=stdin, capture_output=True, timeout=DEADLINE, check=False,
            )
        except subprocess.TimeoutExpired:
            self.fail(f"still running {DEADLINE} s after Ctrl+C: {cli_args}")
        elapsed = time.perf_counter() - started
        return (result.returncode, result.stdout.decode("utf-8", "replace"),
                _clean(result.stderr.decode("utf-8", "replace")), elapsed)


class InterruptTests(_Programs):
    def assert_clean_interrupt(self, code: int, stderr: str) -> None:
        self.assertNotIn("Traceback", stderr)
        self.assertNotIn("Exception ignored", stderr)
        self.assertEqual(code, 130, stderr)
        self.assertEqual(stderr.strip().splitlines()[-1], "lwt: interrupted")

    def test_sequential_loop(self) -> None:
        code, _, stderr, _ = self.interrupted(self.program("loop.lwt", BUSY_SEQUENTIAL))
        self.assert_clean_interrupt(code, stderr)

    def test_busy_task_while_the_main_task_joins_it(self) -> None:
        # The task never reaches a scheduling point; before S60 close() joined
        # its thread forever.
        code, _, stderr, elapsed = self.interrupted(self.program("busy.lwt", BUSY_TASK))
        self.assert_clean_interrupt(code, stderr)
        self.assertLess(elapsed, INTERRUPT_AFTER + 10)

    def test_twenty_yielding_tasks(self) -> None:
        code, _, stderr, _ = self.interrupted(self.program("yielding.lwt", YIELDING_TASKS))
        self.assert_clean_interrupt(code, stderr)

    def test_every_cli_mode_reports_the_interrupt(self) -> None:
        loop = self.program("loop.lwt", BUSY_SEQUENTIAL)
        trace = str(self.folder / "trace.json")
        for args in (("--schedule=random:3", loop), (f"--schedule=fifo", f"--schedule-log={trace}", loop),
                     ("--profile", str(self.folder / "p.json"), loop)):
            with self.subTest(args=args):
                code, _, stderr, _ = self.interrupted(*args)
                self.assert_clean_interrupt(code, stderr)
        self.assertFalse((self.folder / "trace.json").exists(), "no schedule trace after an interrupted run")

    def test_interrupt_while_input_waits_on_a_pipe(self) -> None:
        # A blocking read of an anonymous pipe cannot be interrupted on
        # Windows (a console read can; on POSIX the read is interrupted). On a
        # console Ctrl+C the upstream process ends too and closes the pipe;
        # from then on the program must end at once with the same line.
        path = self.program("wait.lwt", 'fn echo(c) {\n    return receive(c);\n}\n'
                                         'let c = channel();\nlet t = spawn echo(c);\n'
                                         'send(c, input());\nemit join(t);\n')
        process = subprocess.Popen(
            [sys.executable, "-c", WRAPPER, str(REPO_ROOT), str(INTERRUPT_AFTER), path],
            cwd=REPO_ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(INTERRUPT_AFTER + 1.5)
        process.stdin.close()
        try:
            code = process.wait(timeout=DEADLINE)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            self.fail("still running after the interrupt and the end of input")
        stderr = _clean(process.stderr.read().decode("utf-8", "replace"))
        process.stdout.close()
        process.stderr.close()
        self.assert_clean_interrupt(code, stderr)

    def test_repl_drops_the_statement_and_keeps_the_session(self) -> None:
        session = b"let x = 41;\nwhile (true) { x = x; }\nemit x + 1;\n.exit\n"
        code, stdout, stderr, _ = self.interrupted("--repl", stdin=session)
        self.assertNotIn("Traceback", stderr)
        self.assertEqual(code, 0, stderr)
        self.assertIn("interrupted", stderr)
        self.assertEqual(stdout.replace("\r\n", "\n"), "42\n")


class ClosedOutputTests(_Programs):
    def read_one_line_then_close(self, path: str) -> tuple[int, str]:
        process = subprocess.Popen([sys.executable, "-m", "lwt", path], cwd=REPO_ROOT,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        process.stdout.readline()
        process.stdout.close()
        try:
            stderr = process.stderr.read()
            code = process.wait(timeout=DEADLINE)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            self.fail("kept running after its reader went away")
        finally:
            process.stderr.close()
        return code, _clean(stderr.decode("utf-8", "replace"))

    def assert_write_failure(self, code: int, stderr: str, path: str) -> None:
        self.assertNotIn("Traceback", stderr)
        self.assertNotIn("Exception ignored", stderr)
        self.assertEqual(code, 3, stderr)
        last = stderr.strip().splitlines()[-1]
        self.assertTrue(last.startswith(path), last)
        self.assertRegex(last, WRITE_FAILURE)

    def test_main_task_output(self) -> None:
        path = self.program("many.lwt", MANY_LINES)
        code, stderr = self.read_one_line_then_close(path)
        self.assert_write_failure(code, stderr, path)
        self.assertIn(":3:5:", stderr, "the location is the emit statement")

    def test_task_output_names_the_emit_not_an_internal_failure(self) -> None:
        path = self.program("many_task.lwt", MANY_LINES_IN_TASK)
        code, stderr = self.read_one_line_then_close(path)
        self.assert_write_failure(code, stderr, path)
        self.assertNotIn("internal task failure", stderr)

    def test_failure_at_the_final_flush(self) -> None:
        # Three short lines stay in the output buffer; the reader is gone
        # before the program ends, so only the final flush can fail.
        path = self.program("short.lwt", "emit 1;\nemit 2;\nemit 3;\n")
        process = subprocess.Popen([sys.executable, "-m", "lwt", path], cwd=REPO_ROOT,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        process.stdout.close()
        stderr = _clean(process.stderr.read().decode("utf-8", "replace"))
        code = process.wait(timeout=DEADLINE)
        process.stderr.close()
        self.assertNotIn("Traceback", stderr)
        self.assertNotIn("Exception ignored", stderr)
        self.assertEqual(code, 3, stderr)
        self.assertEqual(stderr.strip().splitlines()[-1], "lwt: RuntimeError: could not write standard output")


class ClosedStandardStreamTests(_Programs):
    """A stream the parent closed (``0<&-``, ``1>&-``, ``2>&-``) is None in
    Python. Up to S59 a closed standard input made *every* program stop with
    an AttributeError traceback, even one that never reads input."""

    CLOSE = (
        "import runpy, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "setattr(sys, sys.argv[2], None)\n"
        "sys.argv = ['lwt'] + sys.argv[3:]\n"
        "runpy.run_module('lwt', run_name='__main__', alter_sys=True)\n"
    )

    def run_closed(self, stream: str, *cli_args: str) -> tuple[int, str, str]:
        result = subprocess.run([sys.executable, "-c", self.CLOSE, str(REPO_ROOT), stream, *cli_args],
                                cwd=REPO_ROOT, capture_output=True, timeout=DEADLINE, check=False)
        return (result.returncode, result.stdout.decode("utf-8", "replace").replace("\r\n", "\n"),
                _clean(result.stderr.decode("utf-8", "replace")))

    def test_closed_input_reads_as_end_of_input(self) -> None:
        self.assertEqual(self.run_closed("stdin", self.program("p.lwt", "emit 1;\n")), (0, "1\n", ""))
        reader = self.program("r.lwt", "let line = input();\nemit line == null;\n")
        self.assertEqual(self.run_closed("stdin", reader), (0, "true\n", ""))

    def test_closed_output(self) -> None:
        path = self.program("p.lwt", "let x = 1;\nemit x;\n")
        code, _, stderr = self.run_closed("stdout", path)
        self.assertEqual(code, 3, stderr)
        self.assertEqual(stderr, f"{path}:2:1: RuntimeError: could not write standard output\n")
        code, _, stderr = self.run_closed("stdout", "--check", path)
        self.assertEqual((code, stderr), (3, "lwt: RuntimeError: could not write standard output\n"))

    def test_closed_error_stream_keeps_the_exit_code(self) -> None:
        code, stdout, stderr = self.run_closed("stderr", self.program("p.lwt", "emit 1;\nemit 1 / 0;\n"))
        self.assertEqual((code, stdout, stderr), (3, "1\n", ""))


class _ClosedStream(io.StringIO):
    def write(self, text: str) -> int:  # type: ignore[override]
        raise OSError(22, "Invalid argument")


class InProcessWriteFailureTests(unittest.TestCase):
    def run_program(self, source: str) -> LwtError:
        program = parse(scan(source, "w.lwt"))
        with self.assertRaises(LwtError) as caught:
            execute(program, io.BytesIO(b""), _ClosedStream(), (), source_path="w.lwt")
        return caught.exception

    def test_emit_reports_a_located_runtime_error(self) -> None:
        error = self.run_program("let x = 1;\nemit x;\n")
        self.assertEqual((error.category, error.exit_code), ("RuntimeError", 3))
        self.assertEqual(error.message, "could not write standard output")
        self.assertEqual((error.location.line, error.location.column), (2, 1))

    def test_attempt_can_recover_like_any_runtime_error(self) -> None:
        program = parse(scan('attempt {\n    emit 1;\n} recover (problem) {\n    fail("seen: " + problem.message);\n}\n', "w.lwt"))
        with self.assertRaises(LwtError) as caught:
            execute(program, io.BytesIO(b""), _ClosedStream(), (), source_path="w.lwt")
        self.assertEqual(caught.exception.message, "seen: could not write standard output")


if __name__ == "__main__":
    unittest.main()
