"""Replay a local installer rehearsal with ORBIT_INSTALL_TEST=/path/to/orbit-results."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import orbit_install as install


@unittest.skipUnless(os.environ.get("ORBIT_INSTALL_TEST"), "Set ORBIT_INSTALL_TEST to replay installer logs")
class InstallTests(unittest.TestCase):
    def test_reject_incomplete_or_inconsistent_history(self):
        root = Path(os.environ["ORBIT_INSTALL_TEST"])
        for side in ("direct", "packaged"):
            app = root / side
            host = install.read(app / "native.json")["target"]
            with tempfile.TemporaryDirectory() as work:
                out = Path(work) / "trial"
                shutil.copytree(root / (side + "-install"), out)

                def verify():
                    return install.verify(out, app, host, install.pinned())

                self.assertGreater(verify()["rejected"], 0)
                path = out / "commands.jsonl"
                original = path.read_bytes()
                rows = [json.loads(line) for line in original.splitlines()]
                for fault in ("truncated", "accepted", "tally", "approval"):
                    changed = [dict(row) for row in rows]
                    if fault == "truncated":
                        changed.pop()
                    elif fault == "accepted":
                        next(r for r in changed if r["exit"] == 1)["exit"] = 0
                    elif fault == "tally":
                        next(r for r in changed if "--count" in r["argv"])["stdout"] = "37\n"
                    else:
                        row = next(r for r in changed if r["argv"][1] == "list" and json.loads(r["stdout"]))
                        item = json.loads(row["stdout"])[0]
                        row["stdout"] = json.dumps([dict(item, approved=False)])
                    path.write_text("".join(json.dumps(r) + "\n" for r in changed), encoding="utf8")
                    with self.subTest(side=side, fault=fault), self.assertRaises(ValueError):
                        verify()
                path.write_bytes(original)
                case = out / "upgraded.json"
                result = install.read(case)
                result["cases"][0]["status"] = "fail"
                install.write_json(case, result)
                with self.assertRaisesRegex(ValueError, "extension outcome"):
                    verify()
