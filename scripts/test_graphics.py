"""Regression cases for independent checks of archived window measurements."""
import json
from pathlib import Path
import unittest

from collect_suite_reports import verify_graphics

RESULTS = Path(__file__).resolve().parents[1] / "research/results"


class GraphicsDependencies(unittest.TestCase):
    def test_python_example_requires_verified_wheels(self):
        project = Path(__file__).resolve().parents[1] / "tests/graphics/python"
        lock = (project / "requirements.txt").read_text(encoding="utf-8")
        lines = [line.strip() for line in lock.replace("\\\n", " ").splitlines()
                 if line.strip() and not line.startswith("#")]
        self.assertIn("--only-binary :all:", lines)
        lines.remove("--only-binary :all:")
        self.assertEqual({line.split("==")[0] for line in lines}, {"pygame-ce", "moderngl", "glcontext"})
        for line in lines:
            self.assertRegex(line, r"^[\w-]+==\d+\.\d+\.\d+(?:\s+--hash=sha256:[0-9a-f]{64})+$")
        self.assertIn("pip install --require-hashes -r requirements.txt",
                      (project / "README.md").read_text(encoding="utf-8"))


def report(file="linux-x64-js-delayed.json"):
    row = json.loads((RESULTS / file).read_bytes())
    return row["graphics"], {case["id"]: case["status"] for case in row["cases"]}


class FrameEvidence(unittest.TestCase):
    def test_slow_intervals_and_failed_reports_are_preserved(self):
        verify_graphics(*report())
        g, states = report("814c629-macos-arm64-js-failure.json")
        verify_graphics(g, states)
        for case in ("G02", "G03", "G04"):
            with self.subTest(case=case), self.assertRaises(ValueError):
                verify_graphics(g, {**states, case: "pass"})

    def test_reject_inconsistent_timings(self):
        g, states = report()
        for key in ("fps", "frames", "median_ms", "p95_ms", "over_33_ms", "seconds"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_graphics({**g, key: 0}, states)
        g["frame_intervals_ms"][0] = float("nan")
        with self.assertRaises(ValueError):
            verify_graphics(g, states)

    def test_each_panel_needs_evidence_of_motion(self):
        for panel in (0, 1):
            g, states = report()
            samples = g["sample_fingerprints"]
            samples[2][panel][1] = 0
            with self.assertRaisesRegex(ValueError, "motion"):
                verify_graphics(g, states)
            samples[2][panel] = samples[1][panel]
            with self.assertRaisesRegex(ValueError, "motion"):
                verify_graphics(g, states)
