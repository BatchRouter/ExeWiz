"""Run with python -m unittest discover -s scripts -p test_orbit_build_checks.py.

Set EWIZ to a reviewed binary to include the native compiler and package integration run.
"""
import json
import os
from pathlib import Path
import struct
import subprocess as sp
import sys
import tempfile
import unittest
from zipfile import ZipFile

import orbit_build_checks as checks


class BuildChecks(unittest.TestCase):
    def test_elf_requires_executable_entry(self):
        image = bytearray(256)
        image[:7] = b"\x7fELF\x02\x01\x01"
        struct.pack_into("<HHIQQ", image, 16, 3, 62, 1, 0x400080, 64)
        struct.pack_into("<HH", image, 54, 56, 1)
        struct.pack_into("<IIQQQQ", image, 64, 1, 5, 128, 0x400080, 0, 128)
        self.assertEqual(checks.native_target(image), "linux-x64")
        struct.pack_into("<H", image, 18, 183)
        self.assertEqual(checks.native_target(image), "linux-arm64")
        for offset, value in [(68, 4), (18, 0), (4, 1), (16, 1), (24, 127)]:
            bad = image.copy()
            bad[offset] = value
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                checks.native_target(bad)
        with self.assertRaises(ValueError):
            checks.native_target(image[:-1])

    def test_pe_rejects_dll_and_invalid_sections(self):
        image = bytearray(512)
        image[:2] = b"MZ"
        struct.pack_into("<I", image, 60, 64)
        image[64:68] = b"PE\0\0"
        struct.pack_into("<HH12xHH", image, 68, 0x8664, 1, 112, 2)
        struct.pack_into("<H", image, 88, 0x20B)
        struct.pack_into("<I", image, 104, 0x1000)
        struct.pack_into("<III12xI", image, 212, 0x1000, 256, 256, 0x20000000)
        self.assertEqual(checks.native_target(image), "windows-x64")
        struct.pack_into("<H", image, 68, 0xAA64)
        self.assertEqual(checks.native_target(image), "windows-arm64")
        for offset, value in [(87, 0x20), (89, 1), (239, 0), (60, 255), (68, 0)]:
            bad = image.copy()
            bad[offset] = value
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                checks.native_target(bad)
        with self.assertRaises(ValueError):
            checks.native_target(image[:120])

    def test_archive_checks_source_bytes_even_with_new_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "main.cpp").write_bytes(b"int main(){}\n")
            files = checks.fingerprint(folder)
            package = folder / "test.ewz"
            for contents in (b"int main(){}\n", b"changed"):
                with ZipFile(package, "w") as archive:
                    archive.writestr("project/main.cpp", contents)
                    archive.writestr("manifest.json", json.dumps({"format": "ewz-project-lab-1", "files": files}))
                if contents == b"changed":
                    with self.assertRaisesRegex(ValueError, "Changed member"):
                        checks.verify_archive(package, files, checks.digest(package))
                else:
                    checks.verify_archive(package, files, checks.digest(package))
                with self.assertRaisesRegex(ValueError, "reviewed digest"):
                    checks.verify_archive(package, files, "0" * 64)

    def test_missing_tool_and_reuse(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "new run"
            args = [sys.executable, checks.SCRIPT, "--ewiz", str(out / "missing"), "--output", str(out)]
            self.assertEqual(sp.run(args, capture_output=True).returncode, 3)
            report = (out / "report.json").read_bytes()
            self.assertEqual(json.loads(report)["controls"], "blocked")
            self.assertEqual(sp.run(args, capture_output=True).returncode, 2)
            self.assertEqual((out / "report.json").read_bytes(), report)

    @unittest.skipUnless(os.environ.get("EWIZ"), "Set EWIZ to include the real command-line integration test")
    def test_real_project_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "Build evidence 雪"
            args = [sys.executable, checks.SCRIPT, "--ewiz", os.environ["EWIZ"], "--output", str(out)]
            result = sp.run(args, capture_output=True, timeout=300)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads((out / "report.json").read_bytes())
            self.assertEqual(report["controls"], "pass")
            self.assertEqual(report["cases"]["B01"]["status"], "pass")
            self.assertEqual(report["cases"]["B04"]["status"], "pass")
            self.assertEqual(report["cases"]["B07"]["status"], "pending")
            self.assertEqual(report["cases"]["R04"]["status"], "pending")
            self.assertEqual(report["retry"][1]["stdout"], "42")


if __name__ == "__main__":
    unittest.main()
