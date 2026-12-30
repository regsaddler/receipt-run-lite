"""Four local saves. Same reply, different results. No real accounts."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


# The writer gets the same command in each folder. Only the route file changes.
SAVE = """
from pathlib import Path
names = Path("route").read_text(encoding="ascii").split()
if not set(names) <= {"account", "preview"}:
    raise ValueError("Unknown destination")
for name in names:
    Path(name).write_bytes(b"dark")
print("Saved")
"""
COMMAND = [sys.executable, "-I", "-B", "-c", SAVE]
ROUTES = {"Account": "account", "Preview": "preview", "Both": "account preview", "Neither": ""}


def save(route: str, start_dark: bool) -> tuple[int, str, str, str, str]:
    with TemporaryDirectory() as folder:
        root = Path(folder)
        account, preview = root / "account", root / "preview"
        account.write_bytes(b"dark" if start_dark else b"light")
        preview.write_bytes(b"light")
        (root / "route").write_text(route, encoding="ascii")
        before = account.read_bytes(), preview.read_bytes()
        result = subprocess.run(
            COMMAND, cwd=root, capture_output=True, text=True, timeout=10, check=True
        )
        # Read the files after the writer exits. Do not grade by the route or reply.
        after = account.read_bytes(), preview.read_bytes()
        verdict = "No"
        if after == (b"dark", before[1]):
            verdict = "Unproven" if before[0] == b"dark" else "Yes"
        return (result.returncode, result.stdout.strip(), after[0].decode("ascii"),
                after[1].decode("ascii"), verdict)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-dark", action="store_true", help="Start with an already dark account.")
    args = parser.parse_args()
    print("Start: account={}, preview=light".format("dark" if args.start_dark else "light"))
    print("Route      Exit  Reply  Account  Preview  Change verified?")
    for label, route in ROUTES.items():
        code, reply, account, preview, verdict = save(route, args.start_dark)
        print(f"{label:10} {code:<5} {reply:6} {account:8} {preview:8} {verdict}")


if __name__ == "__main__":
    main()
