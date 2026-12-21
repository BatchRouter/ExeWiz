"""Small, host-independent checks for the native mobile experiment."""
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from orbit import check_apk, check_report, check_trial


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
