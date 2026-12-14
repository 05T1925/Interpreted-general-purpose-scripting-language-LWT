"""S47: the submission package must be complete, self-consistent and read-only.

Covers:
  * SUBMISSION.md exists with the eight course items and every referenced path
    present in the repository;
  * build_submission produces a bundle that ``git bundle verify`` accepts, a
    zip whose ``manifest.sha256`` matches every entry, and leaves protected
    evidence untouched;
  * verify_fresh_clone has an honest missing-bundle error and a correct
    black-box parser.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from tools import build_submission
from tools import verify_fresh_clone

ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "SUBMISSION.md"

REQUIRED_PATHS = [
    "docs/language-spec.md",
    "lwt",
    "tests/cases",
    "reports/performance.md",
    "docs/developer-guide.md",
    ".agents/skills/lwt-app/SKILL.md",
    "app/log_report.lwt",
    "app/lwt_snake/game.lwt",
    "slides/LWT介绍.pptx",
    "slides/LWT现场验收.pptx",
    "tools/onsite_demo.py",
    "docs/onsite-runbook.md",
    "docs/agent-dev-log.md",
    "docs/s61-acceptance-recap.md",
    "reports/onsite-1214-blackbox.txt",
]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SubmissionDocTests(unittest.TestCase):
    def test_submission_md_lists_all_eight_items(self) -> None:
        self.assertTrue(SUBMISSION.exists(), "SUBMISSION.md must be generated at the repo root")
        text = SUBMISSION.read_text(encoding="utf-8")
        for number in range(1, 9):
            self.assertRegex(text, rf"(?m)^\| {number} \|", f"missing item {number}")
        self.assertIn("三分钟验收路径", text)
        self.assertIn("未验证项", text)
        self.assertEqual(text, build_submission.submission_markdown())
        onsite = json.loads((ROOT / "docs/delivery-manifest.json").read_text(encoding="utf-8"))["onsite"]
        for key in ("ppt", "runbook", "demo"):
            self.assertIn(onsite[key], text)
        self.assertEqual(_sha(ROOT / onsite["ppt"]), onsite["sha256"])
        self.assertIn(f"{onsite['demo']} --all-tests", text)
        demo = subprocess.run(
            [sys.executable, "-X", "utf8", onsite["demo"], "5"], cwd=ROOT,
            capture_output=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(demo.returncode, 0, demo.stderr)
        for marker in ("分支和循环片段", "先运行静态检查", "Skill 使用方式", "Check passed"):
            self.assertIn(marker, demo.stdout)

    def test_every_referenced_path_exists(self) -> None:
        for rel in REQUIRED_PATHS:
            self.assertTrue((ROOT / rel).exists(), f"SUBMISSION.md references missing {rel}")


class BuildPackageTests(unittest.TestCase):
    def test_build_produces_verifiable_bundle_and_zip(self) -> None:
        protected = [ROOT / "bench/results.json", ROOT / "reports/performance.md"]
        before = {path: _sha(path) for path in protected if path.exists()}

        with tempfile.TemporaryDirectory(prefix="lwt-s47-pkg-") as folder:
            out = Path(folder) / "pkg"
            code = build_submission.main(["--out", str(out), "--no-latest"])
            self.assertEqual(code, 0)
            record = json.loads((out / "build.json").read_text(encoding="utf-8"))

            bundle = ROOT / record["bundle"]["bundle"]
            self.assertTrue(bundle.exists())
            verify = subprocess.run(
                ["git", "bundle", "verify", str(bundle)],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(verify.returncode, 0, verify.stderr)

            zip_path = ROOT / record["zip"]["zip"]
            self.assertTrue(zip_path.exists())
            import zipfile
            with zipfile.ZipFile(zip_path) as zf:
                self.assertIsNone(zf.testzip())
                names = set(zf.namelist())
                self.assertIn("SUBMISSION.md", names)
                self.assertIn("lwt-history.bundle", names)
                manifest = zf.read("manifest.sha256").decode("utf-8").splitlines()
                listed = {}
                for line in manifest:
                    digest, rel = line.split("  ", 1)
                    listed[rel] = digest
                for rel, digest in listed.items():
                    self.assertEqual(
                        hashlib.sha256(zf.read(rel)).hexdigest(), digest,
                        f"manifest mismatch for {rel}",
                    )
                self.assertEqual(set(listed), names - {"manifest.sha256"})

        after = {path: _sha(path) for path in protected if path.exists()}
        self.assertEqual(before, after, "build must not modify protected evidence")


class BundleTipTests(unittest.TestCase):
    def test_bundle_tip_is_head_on_a_branch_and_on_a_detached_tag(self) -> None:
        """S56/S57: the guard read refs/heads/main as "the packaged tip".

        That failed the v0.3.0 tag run on CI (no local branches at all) and
        every build on a feature branch (main is an older commit). The tip
        is the bundle's HEAD entry, which `--branches --tags HEAD` always adds.
        """

        def git(repo: Path, *args: str) -> str:
            return subprocess.run(
                ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                cwd=repo, capture_output=True, text=True, check=True,
            ).stdout.strip()

        with tempfile.TemporaryDirectory(prefix="lwt-bundle-tip-") as folder:
            repo = Path(folder) / "repo"
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
            (repo / "a.txt").write_text("a\n", encoding="utf-8")
            git(repo, "add", "a.txt")
            git(repo, "commit", "-q", "-m", "a")
            main_sha = git(repo, "rev-parse", "HEAD")
            git(repo, "switch", "-q", "-c", "feature")
            (repo / "b.txt").write_text("b\n", encoding="utf-8")
            git(repo, "add", "b.txt")
            git(repo, "commit", "-q", "-m", "b")
            git(repo, "tag", "-a", "v1", "-m", "v1")
            feature_sha = git(repo, "rev-parse", "HEAD")

            def heads(name: str) -> str:
                bundle = Path(folder) / name
                git(repo, "bundle", "create", str(bundle), "--branches", "--tags", "HEAD")
                return git(repo, "bundle", "list-heads", str(bundle))

            on_feature = heads("feature.bundle")
            self.assertEqual(build_submission._bundle_tip_sha(on_feature), feature_sha)
            self.assertEqual(build_submission._bundle_main_sha(on_feature), main_sha)

            git(repo, "switch", "-q", "--detach", "v1")
            git(repo, "branch", "-q", "-D", "main", "feature")
            on_tag = heads("tag.bundle")
            self.assertEqual(build_submission._bundle_tip_sha(on_tag), feature_sha)
            self.assertIsNone(build_submission._bundle_main_sha(on_tag))

        legacy = "0123abc refs/heads/main\n"
        self.assertEqual(build_submission._bundle_tip_sha(legacy), "0123abc")


class FreshCloneHelperTests(unittest.TestCase):
    def test_blackbox_parser(self) -> None:
        parsed = verify_fresh_clone._blackbox_counts(
            "Black-box tests: passed=400 failed=0 total=400; elapsed=1s\n"
        )
        self.assertEqual(parsed, {"parsed": True, "passed": 400, "failed": 0, "total": 400})
        self.assertEqual(verify_fresh_clone._blackbox_counts("nope"), {"parsed": False})

    def test_missing_bundle_returns_two(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lwt-s47-missing-") as folder:
            out = Path(folder) / "fresh.json"
            code = verify_fresh_clone.main([
                "--bundle", str(Path(folder) / "does-not-exist.bundle"),
                "--out", str(out),
            ])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
