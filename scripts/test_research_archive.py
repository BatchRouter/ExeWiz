"""Keep every versioned research file in the offline handbook."""
import subprocess
import unittest

from build_manual import EXAMPLES, PAGES, ROOT


class ResearchArchive(unittest.TestCase):
    def test_all_tracked_research_has_a_manual_destination(self):
        names = subprocess.check_output(
            ["git", "ls-files", "-z", "--", "research"], cwd=ROOT
        ).decode("utf-8").split("\0")
        tracked = set(filter(None, names))
        self.assertIn("research/README.md", tracked)
        self.assertEqual(tracked - PAGES.keys() - EXAMPLES.keys(), set())
