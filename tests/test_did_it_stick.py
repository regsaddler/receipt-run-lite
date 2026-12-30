"""Test both reader entry points and the difference between a reply and an effect."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "did-it-stick"
EXPECTED = [
    ["Account", "0", "Saved", "dark", "light", "Yes"],
    ["Preview", "0", "Saved", "light", "dark", "No"],
    ["Both", "0", "Saved", "dark", "dark", "No"],
    ["Neither", "0", "Saved", "light", "light", "No"],
]


class SaveTests(unittest.TestCase):
    def demo(self, cwd, *args):
        result = subprocess.run(
            [sys.executable, "-I", "-B", *args], cwd=cwd, capture_output=True,
            text=True, timeout=50, check=True,
        )
        self.assertEqual(result.stderr, "")
        return [line.split() for line in result.stdout.splitlines()[2:]]

    def test_readme_and_real_entry_point(self):
        self.assertEqual(self.demo(ROOT, "examples/did-it-stick"), EXPECTED)
        table = [line.strip("|").split("|") for line in
                 (EXAMPLE / "README.md").read_text(encoding="utf-8").splitlines()
                 if line.startswith("| ")]
        self.assertEqual([[c.strip() for c in row] for row in table[2:]], EXPECTED)

    def test_matching_final_values_do_not_prove_a_change(self):
        rows = self.demo(EXAMPLE, ".", "--start-dark")
        self.assertEqual(rows[0][1:], ["0", "Saved", "dark", "light", "Unproven"])
        self.assertEqual(rows[-1][1:], rows[0][1:])
        self.assertEqual([r[-1] for r in rows], ["Unproven", "No", "No", "Unproven"])

    def test_receipts_match_on_selected_fields_not_effects(self):
        demo = runpy.run_path(str(EXAMPLE / "__main__.py"))
        signatures = set()
        for label, _, _, account, preview, _ in EXPECTED:
            with self.subTest(route=label), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "route").write_text(demo["ROUTES"][label], encoding="ascii")
                for name in ("account", "preview"):
                    (root / name).write_bytes(b"light")
                subprocess.run(
                    [sys.executable, "-I", "-B", str(ROOT / "receipt_run.py"),
                     "--output", "run.json", "--timeout", "10", "--", *demo["COMMAND"]],
                    cwd=root, capture_output=True, check=True, timeout=20,
                )
                receipt = json.loads((root / "run.json").read_bytes())
                self.assertEqual(receipt["execution"]["exit_code"], 0)
                self.assertFalse(receipt["execution"]["timed_out"])
                for name, expected in (("stdout", b"Saved\n"), ("stderr", b"")):
                    actual = (root / f"run.{name}").read_bytes()
                    self.assertEqual(actual.replace(b"\r\n", b"\n"), expected)
                    self.assertEqual(receipt["outputs"][name]["sha256"], hashlib.sha256(actual).hexdigest())
                signatures.add((receipt["command"]["argv_sha256"], receipt["outputs"]["stdout"]["sha256"],
                                receipt["outputs"]["stderr"]["sha256"]))
                self.assertEqual((root / "account").read_bytes(), account.encode())
                self.assertEqual((root / "preview").read_bytes(), preview.encode())
        self.assertEqual(len(signatures), 1)


if __name__ == "__main__":
    unittest.main()
