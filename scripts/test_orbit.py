"""Small, host-independent checks for the native mobile experiment."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from orbit import IDS, check_apk, check_catalog, check_report, check_trial


class OrbitTests(unittest.TestCase):
    def test_require_both_native_machine_types(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "app.apk"
            for machines in [(183, 62), (62, 183), (183,), (183, 0), ()]:
                with ZipFile(path, "w") as archive:
                    for abi, machine in zip(("arm64-v8a", "x86_64"), machines):
                        header = b"\x7fELF\x02\x01" + bytes(10) + struct.pack("<HH", 3, machine)
                        archive.writestr(f"lib/{abi}/libapp.so", header)
                if machines == (183, 62):
                    check_apk(path)
                else:
                    with self.assertRaises(ValueError):
                        check_apk(path)

    def test_reject_empty_failed_or_impossible_measurements(self):
        report = dict(passed=4, failed=0, untested=3, fps=60, medianMs=16, p95Ms=19)
        check_report(report)
        for key, value in (("failed", 1), ("passed", 0), ("fps", 0), ("untested", -1),
                           ("p95Ms", 12), ("medianMs", "NaN"), ("fps", "inf")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_report({**report, key: value})

    def test_require_a_full_cycle_and_independent_check_results(self):
        report = dict(passed=4, failed=0, untested=0, frames=6, elapsed=6.0, fps=1,
                      medianMs=1000, p95Ms=1000, intervalsMs=[1000] * 6,
                      checks=dict(model=True, timing=True, shape=True, image=True))
        check_trial(report)
        for key, value in (("frames", 0), ("elapsed", 5.9), ("fps", 9),
                           ("intervalsMs", [10] * 6), ("passed", 3),
                           ("checks", {**report["checks"], "image": False})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_trial({**report, key: value})

    def test_incomplete_catalog_cannot_claim_success(self):
        rows = [dict(id=case, name="Test", status="pending", expected="42", observed="Not run")
                for case in IDS]
        session = dict(schema=1, seed=42, language="C++", selection="", running=False, cases=rows)
        with TemporaryDirectory() as root:
            path = Path(root) / "catalog.json"
            path.write_text(json.dumps(session))
            self.assertEqual(len(check_catalog(path, 3)), 83)
            with self.assertRaises(ValueError):
                check_catalog(path, 0)
            for changes in (dict(running=True), dict(selection="N03"), dict(seed=0),
                            dict(cases=rows[:-1]), dict(cases=rows[::-1]),
                            dict(cases=[rows[1], *rows[1:]])):
                path.write_text(json.dumps({**session, **changes}))
                with self.assertRaises(ValueError):
                    check_catalog(path, 3)
            for state in ("pass", "fail", "skipped", "cancelled"):
                rows[0]["status"] = state
                path.write_text(json.dumps(session))
                with self.subTest(state=state), self.assertRaises(ValueError):
                    check_catalog(path, 3)
            for row in rows:
                row.update(status="pass", observed="42")
            path.write_text(json.dumps(session))
            self.assertEqual(set(check_catalog(path, 0).values()), {"pass"})
            with self.assertRaises(ValueError):
                check_catalog(path, 3)
