"""Regression cases for independent checks of archived window measurements."""
import json
from pathlib import Path
import unittest

from collect_suite_reports import verify_graphics

RESULTS = Path(__file__).resolve().parents[1] / "research/results"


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
