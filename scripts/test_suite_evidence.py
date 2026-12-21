"""Cross-check the archived release, candidate and desktop measurements."""

import csv
import json
import re
import unittest
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[1] / "research"
SUITE = RESEARCH / "suite"


def rows(filename):
    with (RESEARCH / "results" / filename).open(encoding="utf-8") as records:
        return list(csv.DictReader(records, delimiter="\t"))


def digests(name):
    lines = (SUITE / name).read_text(encoding="utf-8").splitlines()
    return sorted(tuple(line.split("  ", 1)) for line in lines)


class SuiteEvidence(unittest.TestCase):
    def test_release_matrix_matches_inventory_and_pinned_builds(self):
        matrix = rows("installer-matrix.tsv")
        inventory = json.loads(
            (SUITE / "repositories.json").read_text(encoding="utf-8")
        )
        projects = {
            p["name"] for p in inventory["projects"] + inventory["previewProjects"]
        }
        projects.add(inventory["workspace"].split("/")[-1])
        self.assertEqual({r["repository"] for r in matrix}, projects)
        tags = re.findall(
            r"^\| \[(\w+) (v[^\]]+)\]",
            (SUITE / "published.md").read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        self.assertEqual(len(tags), 136)
        self.assertCountEqual(tags, [(r["repository"], r["release"]) for r in matrix])
        current, history = [], []
        for row in matrix:
            if row["package_kind"] == "current-native":
                current.append((row["sha256"], row["file"]))
            elif row["package_kind"] != "published-bootstrap":
                name = "/".join(row[key] for key in ("repository", "release", "file"))
                history.append((row["sha256"], name))
        self.assertEqual(sorted(current), digests("candidate-SHA256SUMS"))
        self.assertEqual(sorted(history), digests("history-SHA256SUMS"))

    def test_desktop_results_cover_every_linux_candidate(self):
        launches = rows("linux-menu.tsv")
        expected = {
            (row["repository"], row["release"][1:], row["sha256"])
            for row in rows("installer-matrix.tsv")
            if row["package_kind"] == "current-native"
            and "linux-x64" in row["extracted_targets"]
        }
        published = next(
            row
            for row in rows("installer-matrix.tsv")
            if row["package_kind"] == "published-bootstrap"
            and row["release"] == "v0.2.14"
        )
        expected.add(("StartWiz", "0.2.14", published["sha256"]))
        actual = set()
        for row in launches:
            for mode in ("menu", "file"):
                for field, minimum in (("width", 200), ("height", 120), ("colors", 16)):
                    self.assertGreaterEqual(int(row[f"{mode}_{field}"]), minimum)
            self.assertEqual(row["removed"], "yes")
            key = row["repository"], row["version"], row["sha256"]
            if row["repository"] == "StartWiz" and row["origin"] == "candidate":
                self.assertNotEqual(row["sha256"], published["sha256"])
                continue
            actual.add(key)
        self.assertEqual(actual, expected)
        self.assertEqual(len(launches), len(expected) + 1)

    def test_terminal_comparisons_use_the_desktop_candidates(self):
        packages = {
            (row["repository"], row["version"], row["sha256"])
            for row in rows("linux-menu.tsv")
            if row["origin"] == "candidate"
        }
        flags = {"--version", "--help", "--ewz-test-unknown-flag"}
        comparisons = rows("linux-cli.tsv")
        self.assertCountEqual(
            [
                (r["repository"], r["version"], r["candidate_sha256"], r["argument"])
                for r in comparisons
            ],
            [(*package, flag) for package in packages for flag in flags],
        )
        for row in comparisons:
            self.assertEqual(row["direct_exit"], row["ewz_exit"])
            error = row["argument"] == "--ewz-test-unknown-flag"
            self.assertEqual(error, int(row["direct_exit"]) != 0)
            self.assertEqual(error, int(row["direct_stderr_bytes"]) > 0)
            self.assertEqual(not error, int(row["direct_stdout_bytes"]) > 0)
            self.assertIn(row["output_comparison"], {"exact", "command-name"})
        self.assertEqual(
            sum(r["output_comparison"] == "exact" for r in comparisons), 31
        )
