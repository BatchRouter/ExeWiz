"""Reject partial native extension evidence, including plausible success summaries."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import orbit_extension as extension


class ExtensionTests(unittest.TestCase):
    def test_require_the_extension_once_per_android_slice(self):
        with TemporaryDirectory() as work:
            apk = Path(work) / "app.apk"
            with ZipFile(apk, "w") as archive:
                for abi in ("arm64-v8a", "x86_64"):
                    archive.writestr(f"lib/{abi}/liborbit.so", b"fixture")
                archive.writestr("lib/arm64-v8a/liborbit_extension.so", b"fixture")
            with self.assertRaisesRegex(ValueError, "x86_64"):
                extension.check_android(apk)
            with ZipFile(apk, "a") as archive:
                archive.writestr("lib/x86_64/liborbit_extension.so", b"fixture")
            extension.check_android(apk)

    def test_wrong_library_name_and_hidden_failure(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "missing-B10.json"
            row = dict(id="B10", status="fail", observed="cannot load orbit_extension.dll")
            for changes in ({}, {"observed": "cannot load other.dll"}, {"status": "pass"}):
                doc = dict(selection="B10", running=False, cases=[{**row, **changes}])
                path.write_text(json.dumps(doc))
                if changes:
                    with self.assertRaises(ValueError):
                        extension.inspect_trial(path, "B10", True, "orbit_extension.dll")
                else:
                    self.assertEqual(extension.inspect_trial(path, "B10", True, "orbit_extension.dll"), row)

    def test_widths_and_retained_callbacks_are_mandatory(self):
        abi = ("C/C, C++/C, C/C++ record 24, offsets 0/8/16 pointer/long/size_t 8/4/8 "
               "sums 55/50, float4 guarded 4100ff, free once sync and worker callbacks 8/9/10 drained "
               "private symbol hidden")
        runtime = "C boundary status 17 inner then outer cleanup retry 42 generated int/double async RTTI"
        def report(a, b):
            return {"cases": [dict(id="B09", status="pass", observed=a), dict(id="B10", status="pass", observed=b)]}
        extension.check_exports(report(abi, runtime), True)
        with self.assertRaisesRegex(ValueError, "B09"):
            extension.check_exports(report(abi, runtime), False)
        with self.assertRaisesRegex(ValueError, "B09"):
            extension.check_exports(report(abi.replace("drained", ""), runtime), True)
        with self.assertRaisesRegex(ValueError, "B10"):
            extension.check_exports(report(abi, runtime.replace("42", "41")), True)
