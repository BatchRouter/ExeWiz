"""Run the built app from a clean working directory with an isolated SDK save path."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
if len(sys.argv) < 2:
    raise SystemExit("Pass the command from README.md")
command = [str((root / arg).resolve()) if (root / arg).is_file() else arg for arg in sys.argv[1:]]
with tempfile.TemporaryDirectory(prefix="Tally sample ") as work:
    limit = Path(work) / "assets/counter/limit.txt"
    limit.parent.mkdir(parents=True)
    limit.write_bytes((root / "assets/counter/limit.txt").read_bytes().replace(b"\r\n", b"\n"))
    env = dict(os.environ, EXEWIZ_SDK_VERSION="1", EXEWIZ_SAVE_DIR=work)

    def check(count, action, result):
        run = subprocess.run([*command, str(count), action], cwd=work, env=env,
                             capture_output=True, timeout=30, text=True)
        want = (2, "") if result is None else (0, f"{result}\n")
        if (run.returncode, run.stdout) != want or run.stderr:
            raise SystemExit(f"Unexpected result for {action} at {count}: {run!r}")

    for case in json.loads((root / "tests/cases.json").read_bytes()):
        check(*case)
    limit.write_bytes(b"007\n")
    check(7, "add", 7)
    limit.unlink()
    check(0, "add", None)
    print("PASS counter actions, bounds, invalid event, changed limit and missing asset")
