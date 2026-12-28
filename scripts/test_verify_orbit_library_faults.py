"""The fault driver must reject unrelated errors and missing test coverage."""
import json
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from verify_orbit_library_faults import FAULTS, trial


class LibraryControls(unittest.TestCase):
    def test_substitutions_match_the_reviewed_source_exactly_once(self):
        source = Path(__file__).resolve().parents[1] / "tests/orbit/core/abi"
        self.assertEqual(len(set(item[0] for item in FAULTS)), 14)
        for label, file, old, new, case, message in FAULTS:
            with self.subTest(label=label):
                self.assertEqual((source / file).read_text().count(old), 1)
                self.assertNotEqual(old, new)
                self.assertIn(case, ("B09", "B10"))
                self.assertTrue(message)

    def test_wrong_exit_case_or_diagnostic_rejected(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            report = folder / "result.json"
            for code, case, diagnostic in [(0, "B09", "layout"), (1, "B10", "layout"),
                                           (1, "B09", "cannot load"), (1, "B09", "layout")]:
                row = dict(id=case, status="fail", observed=diagnostic)
                report.write_text(json.dumps(dict(selection=case, running=False, cases=[row])))
                with self.subTest(code=code, case=case, diagnostic=diagnostic), patch(
                        "verify_orbit_library_faults.sp.run", return_value=CompletedProcess([], code)):
                    args = (folder / "orbit", folder, "B09", report, "layout")
                    if (code, case, diagnostic) == (1, "B09", "layout"):
                        self.assertEqual(trial(*args)[1], diagnostic)
                    else:
                        with self.assertRaises(ValueError):
                            trial(*args)
