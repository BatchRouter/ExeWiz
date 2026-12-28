"""Recompute the counter transcript without executing any retrieved programs."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import orbit_children as children
from orbit_interaction import record


class CounterTests(unittest.TestCase):
    def test_artifacts_require_distinct_children_complete_output_and_private_data(self):
        report = dict(binary_sha256="exe", before=record(37).hex(), after=record(37).hex(),
                      invalid=[], sessions=[], lock=dict(held=3, released=0, missing=1))
        for args, data, expected in children.INVALID:
            report["invalid"].append(children.exchange(args, data, expected, b"", 2))
        for pid, (start, data, expected) in enumerate(children.COUNTERS, 101):
            reply = children.exchange(["--count", str(start), "--stream"], data, expected, b"", 0)
            report["sessions"].append(dict(ready=f"{start}\n", pid=pid, **reply))
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "children.json"
            def verify(data):
                children.write_json(path, data)
                return children.verify(path, "exe")
            self.assertEqual(verify(report), dict(invalid=6, simultaneous=4, lock=report["lock"]))
            for change in (dict(held=0), dict(released=3), dict(missing=3), dict(missing=True)):
                self.assertRaises(ValueError, verify, dict(report, lock=dict(report["lock"], **change)))
            for bad in (dict(report, after=record(38).hex()), dict(report, binary_sha256="other"),
                        dict(report, sessions=report["sessions"][:-1]), dict(report, invalid=[])):
                self.assertRaises(ValueError, verify, bad)
            for key, value in (("ready", "5\n"), ("pid", 101), ("exit", False), ("stdout_hex", "00"),
                               ("input_hex", ""), ("stderr_hex", "ff"), ("argv", ["--count"])):
                bad = deepcopy(report)
                bad["sessions"][1][key] = value
                with self.subTest(key=key):
                    self.assertRaises(ValueError, verify, bad)
            for name in ("exit", "stdout_hex"):
                bad = deepcopy(report)
                bad["invalid"][0][name] = 0 if name == "exit" else "31"
                self.assertRaises(ValueError, verify, bad)

    def test_require_complete_filesystem_report(self):
        message = ("Case collision, Unicode distinct, 6 reserved slots, hidden metadata, long path, "
                   "open replacement retried, hard link verified, symlink refused, child lock denied then acquired")
        row = dict(id="S06", status="pass", observed=message)
        children.check_filesystem([row])
        for rows in ([], [row, row], [dict(row, status="blocked")]):
            self.assertRaises(ValueError, children.check_filesystem, rows)
        for part in message.split(", "):
            self.assertRaises(ValueError, children.check_filesystem, [dict(row, observed=message.replace(part, ""))])
