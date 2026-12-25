"""Tests for the independent byte and process controls. No desktop build required."""

import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

import orbit_controls as controls


class MediaControls(unittest.TestCase):
    def test_reference_and_versioned_seed(self):
        for seed, source, answer in [
            (None, "7d881086b9ba0f87ecbcf10e461d7454c2e5a62d720a89c3062ba3452244887c",
             "3c8602ff93878126adbdef2a326dd318c74bcdf87d47b614ef3435c57e0104ca"),
            (42, "0166b58e30fdcf752ae4733511712e7906e2b3bc9d96be033c1e340f48748f7f",
             "1348449acd5bac81bb3e1430a598b3a1e0b8df1cf8de21e64ca52435892d2dce"),
        ]:
            raw = controls.fixture(seed)
            expected = controls.oracle(raw)
            self.assertEqual(len(expected), 2000)
            self.assertEqual(controls.digest(raw), source)
            self.assertEqual(controls.digest(expected), answer)
            for case in controls.MEDIA:
                controls.compare_bytes(case, raw, expected, expected)
        self.assertNotEqual(controls.fixture(0), controls.fixture())

    def test_independent_pixels_and_signed_samples(self):
        for seed in [None, 0, 42, 2**32 - 1]:
            raw = controls.fixture(seed)
            answer = controls.oracle(raw)
            self.assertEqual(sorted(raw[19:1040:4]), list(range(256)))
            samples = struct.unpack("<480h", raw[1040:])
            self.assertTrue({-32768, 32767, -1, 1}.issubset(samples))
            self.assertEqual(struct.unpack("<480h", answer[1040:]), tuple(int(n / 2) for n in samples))
            for i in range(16, 1040, 4):
                alpha = raw[i + 3]
                self.assertEqual(answer[i + 3], alpha)
                for c in range(i, i + 3):
                    self.assertEqual(answer[c], (raw[c] * alpha + 127) // 255)

    def test_reject_swapped_channels_floor_division_and_truncation(self):
        raw = controls.fixture()
        expected = controls.oracle(raw)
        faulty = bytearray(expected)
        faulty[528], faulty[530] = faulty[530], faulty[528]
        faulty[1044:1046] = struct.pack("<h", -1)
        faulty[12] = 0
        for case, location in [("S04", "header, byte 12"), ("G05", r"pixel \(0,8\) R, byte 528"),
                               ("L03", "sample 2, byte 1044"), ("A01", "sample 2, byte 1044")]:
            with self.subTest(case=case):
                with self.assertRaisesRegex(ValueError, location):
                    controls.compare_bytes(case, raw, expected, faulty)
                with self.assertRaisesRegex(ValueError, "1999"):
                    controls.compare_bytes(case, raw, expected, expected[:-1])


class ProcessControls(unittest.TestCase):
    def test_incomplete_or_contradictory_app_reports(self):
        row = dict(id="G05", name="RGBA", status="pass", expected="bytes", observed="compared")
        report = dict(schema=1, language="C++", seed=42, running=False, selection="G05", cases=[row])
        self.assertEqual(controls.validate_selection(report, "G05", 0), "pass")
        for change in (dict(seed=1), dict(language="wrong"), dict(selection="S05"), dict(running=True),
                       dict(cases=[]), dict(cases=[row, row]), dict(cases=[dict(row, observed="")]),
                       dict(cases=[dict(row, id="S05")]), dict(cases=[dict(row, status="fail")])):
            with self.assertRaises(ValueError):
                controls.validate_selection(dict(report, **change), "G05", 0)
        with self.assertRaises(ValueError):
            controls.validate_selection(report, "G05", 3)
        with self.assertRaises(ValueError):
            json.loads('{"seed":1,"seed":42}', object_pairs_hook=controls.unique)

    def test_refuse_existing_output_and_isolate_child(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "Evidence 雪"
            driver = controls.Driver(Path(sys.executable), output, 0)
            with self.assertRaises(FileExistsError):
                controls.Driver(Path(sys.executable), output, 0)
            action = ("import os,sys; assert os.environ['HOME']==os.getcwd(); "
                      "sys.stdout.buffer.write(sys.stdin.buffer.read()); "
                      "sys.stderr.buffer.write(b'notice'); sys.exit(2)")
            result = driver.invoke("child", ["-c", action], stdin=controls.BINARY)
            self.assertEqual(result, (2, controls.BINARY, b"notice"))
            self.assertEqual(driver.commands[0]["exit"], 2)

    def test_replay_rejects_bad_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            vectors = {}
            for name, seed in (("canonical", None), ("seeded", 42)):
                raw = controls.fixture(seed)
                expected = controls.digest(controls.oracle(raw))
                vectors[name] = dict(input_sha256=controls.digest(raw), expected_sha256=expected,
                                     output_sha256=expected)
            doc = dict(schema=controls.VERSION, seed=42, binary_sha256="b" * 64, binary_unchanged=True,
                       vectors=vectors, cases={case: {"status": "pass"} for case in controls.MEDIA})
            path.write_text(json.dumps(doc))
            self.assertEqual(controls.comparison(path)["seed"], 42)
            for changes in (dict(seed=-1), dict(seed=True), dict(binary_unchanged=False), dict(cases={}),
                            dict(vectors={}), dict(seed=43), dict(schema="unknown")):
                path.write_text(json.dumps(dict(doc, **changes)))
                with self.assertRaises(ValueError):
                    controls.comparison(path)


if __name__ == "__main__":
    unittest.main()
