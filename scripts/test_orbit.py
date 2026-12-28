"""Small, host-independent checks for the native mobile experiment."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from orbit import check_native_log, IDS, compare_android_libraries, check_apk, check_catalog, check_graphics, check_image_formats, check_parallel, check_report, check_trial


class OrbitTests(unittest.TestCase):
    def test_image_evidence(self):
        actual = ("PNG 1083876581, BMP24 2750835629, BMP32 1083876581, GIF 2409254509, "
                  "QOI 1083876581, linear 1083876581, sRGB/1, Orbit, 50+90 ms, 466 rejections")
        row = dict(id="G09", status="pass", observed=actual)
        self.assertEqual(check_image_formats([row]), actual)
        for rows in ([], [row, row], [dict(row, status="blocked")]):
            with self.assertRaises(ValueError):
                check_image_formats(rows)
        for token in actual.split(", "):
            with self.subTest(token=token), self.assertRaises(ValueError):
                check_image_formats([dict(row, observed=actual.replace(token, "?"))])

    def test_compare_raw_android_libraries(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for side in ("direct", "packaged"):
                (root / side).mkdir()

            def create(side, change=None):
                with ZipFile(root / side / "OrbitLab-debug.apk", "w") as archive:
                    archive.writestr("signature", side)
                    for abi in ("arm64-v8a", "x86_64"):
                        for name in ("orbit", "orbit_extension"):
                            path = f"lib/{abi}/lib{name}.so"
                            archive.writestr(path, b"changed" if change == path else b"same")

            create("direct")
            create("packaged")
            compare_android_libraries(root)
            for abi in ("arm64-v8a", "x86_64"):
                for name in ("orbit", "orbit_extension"):
                    path = f"lib/{abi}/lib{name}.so"
                    create("packaged", path)
                    with self.assertRaisesRegex(ValueError, "libraries differ"):
                        compare_android_libraries(root)
                    evidence = json.loads((root / "native-libraries.json").read_bytes())
                    self.assertEqual(evidence["different"], [path])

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

    def test_graphics_rejects_bad_timings_and_frozen_panels(self):
        good = dict(renderer="Test device", glVersion="3.0", elapsed=6.0, frames=6, fps=1,
                    medianMs=1000, p95Ms=1000, intervalsMs=[1000] * 6, slowFramesOver60Hz=6,
                    passed=4, failed=0, untested=0, samples=[[1, 4], [2, 5], [3, 6]],
                    checks=dict(model=True, timing=True, shape=True, image=True))
        check_graphics(good)
        for changes in (dict(glVersion=""), dict(renderer="Unknown"), dict(slowFramesOver60Hz=5),
                        dict(intervalsMs=[800] + [1000]*5), dict(samples=[[1, 4], [1, 5], [1, 6]]),
                        dict(samples=[[1, 4], [2, 4], [3, 4]]), dict(samples=[[0, 4], [2, 5], [3, 6]])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check_graphics({**good, **changes})

    def test_queue_log_requires_each_control(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            log = folder / "mailbox.log"
            valid = ("2: 100 cycles, 500 drains, 1024 normal, 769 after producer cancellation, "
                     "stop, exception, wrong receipt and recovery verified\n"
                     "1/1 Test #2: orbit_mailbox_test ............   Passed    2.92 sec\n"
                     "100% tests passed out of 1\n")
            log.write_text(valid)
            check_native_log(folder, "mailbox")
            for part in ("100 cycles", "500 drains", "1024", "769", "stop", "exception", "wrong receipt",
                         "recovery verified", "orbit_mailbox_test", "Passed"):
                log.write_text(valid.replace(part, "?"))
                with self.assertRaisesRegex(ValueError, "MAILBOX"):
                    check_native_log(folder, "mailbox")

    def test_parallel_workload_counters(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "catalog.json"
            row = dict(id="P08", status="blocked", observed="32/32 batches Queue delivered 1024 then 769 after cancellation.")
            stats = dict(logical_cpus=4, workers=4, peak_tasks=4, batches=32, queue_us=50, queue_delivered=1024, queue_after_cancel=769, elapsed_us=7000)
            def write(**overrides):
                path.write_text(json.dumps(dict(parallel={**stats, **overrides}, cases=[row])))
            write()
            self.assertEqual(check_parallel(path), stats)
            with self.assertRaises(ValueError):
                check_parallel(path, serial=True)
            for change in (dict(workers=5), dict(peak_tasks=5), dict(batches=31), dict(peak_tasks=False),
                           dict(queue_delivered=1023), dict(queue_after_cancel=768), dict(queue_us=True)):
                write(**change)
                with self.assertRaises(ValueError):
                    check_parallel(path)
            write(logical_cpus=1, workers=1, peak_tasks=1)
            check_parallel(path)
            check_parallel(path, serial=True)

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
