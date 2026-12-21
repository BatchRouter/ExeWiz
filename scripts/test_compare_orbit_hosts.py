"""Reject mismatched reports even when the totals happen to agree."""
import unittest
from unittest.mock import patch

import compare_orbit_hosts as hosts


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.rows = dict.fromkeys(hosts.IDS, "pending")
        self.rows["N09"] = "pass"
        self.rows["N10"] = "blocked"

    def test_compare_case_ids_instead_of_totals(self):
        switched = dict(self.rows, N09="blocked", N10="pass")
        with patch.object(hosts, "verify_archive"), patch.object(hosts, "inspect_side", side_effect=[
                dict(cases=self.rows), dict(cases=switched)]):
            with self.assertRaisesRegex(ValueError, "N09.*N10"):
                hosts.compare(hosts.ROOT, "linux-x64", {}, "pin")

    def test_show_missing_checks_and_separate_host_counts(self):
        other = dict(self.rows, N09="blocked")
        report = hosts.summarize({"linux-x64": {"direct": {"cases": self.rows}},
                                  "android": {"direct": {"cases": other}}}, "reviewed")
        self.assertIn("| linux-x64 | 1 | 1 | 81 | 0 | 0 |", report)
        self.assertIn("| Android emulator | 0 | 2 | 81 | 0 | 0 |", report)
        self.assertIn("| N09 | pass | blocked |", report)
        for case in hosts.IDS:
            self.assertEqual(report.count("| " + case + " |"), 1)

    def test_interaction_requires_matching_native_binary_and_complete_trace(self):
        result = dict(status="pass", binary_sha256="actual", physical_input=False, steps=[])
        with patch.object(hosts, "read", return_value=result):
            with self.assertRaisesRegex(ValueError, "Wrong interaction build"):
                hosts.inspect_input(hosts.ROOT, "linux-x64", "direct", "other")
            for host, message in (("windows-x64", "Missing Windows"), ("linux-arm64", "Incomplete Linux")):
                with self.assertRaisesRegex(ValueError, message):
                    hosts.inspect_input(hosts.ROOT, host, "packaged", "actual")
