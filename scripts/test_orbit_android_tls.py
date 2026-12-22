"""Exercise the Android HTTPS driver without touching a device."""
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import orbit_android_tls as probe


ADB = ["adb", "-s", "emulator-5554"]
LOG = """INSTRUMENTATION_RESULT: pid=23
INSTRUMENTATION_RESULT: port=42119
INSTRUMENTATION_RESULT: identity=ewz.test
INSTRUMENTATION_RESULT: https=x86_64/verified
INSTRUMENTATION_CODE: -1
"""


class AndroidTLS(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_device_selection(self):
        with patch.object(sp, "check_output", return_value="0\n") as query:
            for adb in (["adb"], ["adb", "-s", "usb-phone"], ADB):
                with self.assertRaisesRegex(ValueError, "disposable"):
                    probe.run(adb, self.folder)
            query.assert_called_once()

    def test_incomplete_or_failed_instrumentation(self):
        for log in (LOG * 2, LOG.replace("pid=23", "pid=0"), LOG.replace("42119", "65536"),
                    LOG.replace("-1", "0"), LOG + "INSTRUMENTATION_RESULT: failure=exception\n",
                    LOG.replace("x86_64", "unknown"), LOG.replace("verified", "error")):
            with self.subTest(log=log), self.assertRaises(ValueError):
                probe.observation(log)

    def test_remove_only_created_mapping_even_on_error(self):
        for outcome, error in ((LOG, None), (LOG.replace("42119", "12000"), ValueError),
                               (sp.TimeoutExpired("instrument", 45), sp.TimeoutExpired)):
            answer = sp.CompletedProcess([], 0, outcome.encode()) if isinstance(outcome, str) else outcome
            with patch.object(sp, "check_output", return_value="42119\n") as allocate, \
                    patch.object(sp, "run", side_effect=[answer, None]) as run:
                args = (ADB, self.folder, 2, 40001, "ewz.test", b"certificate")
                if error:
                    self.assertRaises(error, probe.exchange, *args)
                else:
                    self.assertEqual(probe.exchange(*args), probe.observation(LOG))
                    self.assertEqual((self.folder / "https-2.log").read_text(), LOG)
                self.assertEqual(allocate.call_args.args[0], ADB + ["reverse", "--no-rebind", "tcp:0", "tcp:40001"])
                self.assertEqual(run.call_args.args[0], ADB + ["reverse", "--remove", "tcp:42119"])

    def test_replay_binds_native_image_controls_and_observations(self):
        controls = self.folder / "OrbitLab-controls.apk"
        controls.write_bytes(b"test instrumentation")
        library = "lib/x86_64/liborbit.so"
        with ZipFile(self.folder / "OrbitLab-debug.apk", "w") as apk:
            apk.writestr(library, b"Java_org_orbitlab_android_HttpsProbe_exchange\0")
        rows = []
        for i in range(8):
            log = LOG.replace("pid=23", f"pid={23+i}")
            (self.folder / f"https-{i}.log").write_text(log)
            rows.append(probe.observation(log))
        report = dict(client=probe.identify(self.folder, "x86_64"), native_checks=rows)
        probe.verify(self.folder, report)
        for key, value in (("abi", "arm64-v8a"), ("pid", True), ("port", 123), ("identity", "wrong.test"),
                           ("verdict", "expired")):
            with patch.dict(rows[2], {key: value}), self.assertRaises(ValueError):
                probe.verify(self.folder, report)
        with patch.dict(report["client"], sha256="0" * 64), self.assertRaises(ValueError):
            probe.verify(self.folder, report)
        controls.write_bytes(b"replacement")
        self.assertRaises(ValueError, probe.verify, self.folder, report)
