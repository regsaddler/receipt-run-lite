from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

import receipt_run

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "receipt_run.py"


class ReceiptRunTests(unittest.TestCase):
    def test_temp_collision_preserves_existing_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            temp.write_bytes(b"owned by another run")
            with self.assertRaises(FileExistsError):
                receipt_run._atomic_json(path, {})
            self.assertEqual(temp.read_bytes(), b"owned by another run")
            self.assertFalse(path.exists())

    def test_receipt_link_rejected_before_launch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            link = root / "linked.json"
            try:
                link.symlink_to(root / "uncreated.json")
            except (NotImplementedError, OSError) as exc:
                self.skipTest(f"symlink unavailable: {exc}")
            result = self.invoke("--output", str(link), "--", sys.executable, "-c", "pass")
            self.assertEqual(result.returncode, 2)
            self.assertTrue(link.is_symlink())
            self.assertEqual(list(root.iterdir()), [link])

    def test_stream_name_rejected_before_launch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for output in (root / "run.stdout", root / "run.stderr"):
                with self.subTest(output=output):
                    result = self.invoke(
                        "--output", str(output), "--", sys.executable, "-c",
                        "import pathlib,sys; pathlib.Path(sys.argv[1]).touch()",
                        str(root / "ran"),
                    )
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(list(root.iterdir()), [])

    def invoke(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_success_writes_hashed_streams_without_raw_argv(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "run.json"
            result = self.invoke(
                "--output",
                str(receipt),
                "--label",
                "smoke-test",
                "--",
                sys.executable,
                "-c",
                "print('hello')",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], "receipt-run-lite/v0.1")
            self.assertEqual(payload["execution"]["exit_code"], 0)
            self.assertFalse(payload["command"]["argv_recorded"])
            self.assertNotIn("argv", payload["command"])
            self.assertEqual((Path(directory) / "run.stdout").read_text(), "hello\n")
            self.assertEqual(payload["outputs"]["stdout"]["bytes"], 6)

    def test_failure_is_preserved_and_returned(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "failed.json"
            result = self.invoke(
                "--output",
                str(receipt),
                "--",
                sys.executable,
                "-c",
                "import sys; print('bad', file=sys.stderr); sys.exit(7)",
            )
            self.assertEqual(result.returncode, 7)
            payload = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertEqual(payload["execution"]["exit_code"], 7)
            self.assertEqual((Path(directory) / "failed.stderr").read_text(), "bad\n")

    def test_record_command_is_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "visible.json"
            result = self.invoke(
                "--output",
                str(receipt),
                "--record-command",
                "--",
                sys.executable,
                "-c",
                "pass",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertTrue(payload["command"]["argv_recorded"])
            self.assertEqual(payload["command"]["argv"][0], sys.executable)

    def test_timeout_is_visible(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "timeout.json"
            result = self.invoke(
                "--output",
                str(receipt),
                "--timeout",
                "0.01",
                "--",
                sys.executable,
                "-c",
                "import time; time.sleep(1)",
            )
            self.assertNotEqual(result.returncode, 0)
            payload = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertTrue(payload["execution"]["timed_out"])

    @unittest.skipIf(sys.platform == "win32", "POSIX process groups required")
    def test_timeout_terminates_descendant_processes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "tree-timeout.json"
            marker = Path(directory) / "descendant-survived"
            child = (
                "import pathlib,time; time.sleep(0.4); pathlib.Path("
                + repr(str(marker))
                + ").write_text('survived')"
            )
            parent = (
                "import subprocess,sys,time; subprocess.Popen([sys.executable, '-c', "
                + repr(child)
                + "]); time.sleep(5)"
            )
            result = self.invoke(
                "--output",
                str(receipt),
                "--timeout",
                "0.1",
                "--",
                sys.executable,
                "-c",
                parent,
            )
            self.assertNotEqual(result.returncode, 0)
            time.sleep(0.6)
            self.assertFalse(marker.exists(), "timed-out descendant remained alive")

    def test_existing_stream_is_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "protected.json"
            stdout = Path(directory) / "protected.stdout"
            stdout.write_text("keep me\n", encoding="utf-8")
            result = self.invoke(
                "--output",
                str(receipt),
                "--",
                sys.executable,
                "-c",
                "print('replacement')",
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(stdout.read_text(encoding="utf-8"), "keep me\n")
            self.assertFalse(receipt.exists())

    def test_failed_launch_leaves_no_partial_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "missing.json"
            result = self.invoke(
                "--output",
                str(receipt),
                "--",
                "receipt-run-lite-command-that-does-not-exist-94b7f6",
            )
            self.assertEqual(result.returncode, 2)
            self.assertFalse(receipt.exists())
            self.assertFalse((Path(directory) / "missing.stdout").exists())
            self.assertFalse((Path(directory) / "missing.stderr").exists())

    @unittest.skipUnless(hasattr(Path, "symlink_to"), "symlinks unavailable")
    def test_symlink_stream_is_never_followed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "linked.json"
            target = Path(directory) / "target.txt"
            target.write_text("keep me\n", encoding="utf-8")
            stdout = Path(directory) / "linked.stdout"
            stdout.symlink_to(target)
            result = self.invoke(
                "--output",
                str(receipt),
                "--",
                sys.executable,
                "-c",
                "print('replacement')",
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(target.read_text(encoding="utf-8"), "keep me\n")
            self.assertFalse(receipt.exists())


if __name__ == "__main__":
    unittest.main()
