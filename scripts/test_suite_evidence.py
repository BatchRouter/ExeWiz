"""Cross-check the archived release, candidate and desktop measurements."""

import csv
import json
import re
import statistics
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
    def test_collection_matches_extraction_and_published_inputs(self):
        matrix = {(r["repository"], r["release"]): r for r in rows("installer-matrix.tsv")}
        records = rows("versioned-installers.tsv")
        index = {(r["product"], r["release"]): r for r in records}
        self.assertEqual(len(records), len(index))
        self.assertEqual(matrix.keys(), index.keys())
        self.assertEqual(sum(r["immutable"] == "Yes" for r in records), 87)
        self.assertEqual(sum(int(r["bytes"]) for r in records), 4_374_938_215)
        kinds = {"published-bootstrap": "Setup", "web": "Pages"}
        for (name, tag), record in index.items():
            extracted = matrix[name, tag]
            self.assertEqual(record["file"], f"{name}-{tag}-Setup.ewz")
            self.assertEqual(record["source"], f"https://github.com/BatchRouter/{name}/releases/tag/{tag}")
            self.assertEqual(record["channel"].lower(), extracted["channel"])
            self.assertEqual(record["kind"], kinds.get(extracted["package_kind"], "App"))
            self.assertEqual(record["targets"].split(","), sorted(extracted["extracted_targets"].split(",")))
            for key in ("bytes", "sha256"):
                self.assertEqual(record[key], extracted[key])

        inputs = rows("installer-inputs.tsv")
        self.assertEqual(len(inputs), 598)
        self.assertEqual({(r["product"], r["release"]) for r in inputs}, index.keys())
        self.assertEqual(len({r["url"] for r in inputs}), len(inputs))
        for asset in inputs:
            name, tag, file = asset["product"], asset["release"], asset["file"]
            self.assertEqual(asset["url"], f"https://github.com/BatchRouter/{name}/releases/download/{tag}/{file}")
            self.assertRegex(asset["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(int(asset["bytes"]), 0)
            if index[name, tag]["kind"] == "Setup":
                self.assertEqual(asset["role"], "setup")
                self.assertEqual(asset["sha256"], index[name, tag]["sha256"])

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

    def test_linux_network_evidence_in_both_modes(self):
        data = json.loads((RESEARCH / "results/e415a53-linux.json").read_bytes())
        self.assertIs(data["qualified"], False)
        self.assertEqual(len(data["package_sha256"]), 8)
        for mode, count in (("headless", 24), ("desktop", 28)):
            self.assertCountEqual([row["language"] for row in data[mode]], data["package_sha256"].keys())
            for row in data[mode]:
                name = row["language"]
                self.assertEqual(row["N12"], f"{name} read 8 bytes and rejected a 7-byte body")
                self.assertIn("N12", row["outcomes"]["pass"])
                self.assertFalse(row["outcomes"].get("fail"))
                self.assertEqual(len(row["outcomes"]["pass"]), count - int(name in ("python", "js")))

    def test_six_host_table_matches_the_recorded_network_runs(self):
        results = RESEARCH / "results"
        data = json.loads((results / "6c75a21.json").read_bytes())
        archives = json.loads((results / "6c75a21-artifacts.json").read_bytes())
        pairs = json.loads((results / "6c75a21-sum.json").read_bytes())
        table = (results / "README.md").read_text(encoding="utf-8")
        self.assertIs(data["qualified"], False)
        self.assertEqual(archives["revision"], data["revision"])
        self.assertEqual(pairs["revision"], data["revision"])
        self.assertEqual(len(archives["archive_digests"]), 18)
        self.assertEqual(pairs["run"], data["headless_run"])
        self.assertEqual(pairs["run"], data["desktop_run"])
        self.assertTrue(pairs["run"].endswith("/" + str(archives["run"])))
        comparisons = [item["image_comparison"] for host in pairs["hosts"].values()
                       for item in host["results"].values()]
        self.assertEqual(len(comparisons), 24)
        self.assertEqual(comparisons.count("identical"), 14)
        systems = {"linux": "Linux", "macos": "macOS", "windows": "Windows"}
        hosts = {f"{system}-{arch}" for system in systems for arch in ("arm64", "x64")}
        self.assertEqual(set(data["headless"]), hosts)
        self.assertEqual(set(data["desktop"]), hosts)
        for host in hosts:
            with self.subTest(host=host):
                languages = {"c", "cpp", "csharp", "go", "java", "rust", "python", "js"}
                if host in {"windows-arm64", "macos-x64"}:
                    languages.remove("java")
                totals = []
                for mode in ("headless", "desktop"):
                    profiles = data[mode][host]
                    self.assertCountEqual([row["language"] for row in profiles], languages)
                    for row in profiles:
                        outcomes = row["outcomes"]
                        self.assertIn("N12", outcomes["pass"])
                        self.assertFalse(outcomes.get("fail"))
                        self.assertEqual(len({case for group in outcomes.values() for case in group}), 83)
                        native = row["language"] not in {"js", "python"}
                        self.assertEqual("B02" in outcomes["pass"], native)
                        self.assertEqual(len(outcomes["pass"]), (23 if mode == "headless" else 27) + native)
                    totals.append(sum(len(row["outcomes"]["pass"]) for row in profiles))
                ranges = []
                for key in ("fps", "p95_ms"):
                    values = [row["graphics"][key] for row in data["desktop"][host]]
                    ranges.append(f"{min(values):.2f}–{max(values):.2f}")
                system, arch = host.split("-")
                label = systems[system] + " " + arch.replace("arm", "Arm")
                cells = [label, len(languages) - 2, 2, *totals, *ranges]
                self.assertIn("| " + " | ".join(map(str, cells)) + " |", table)

    def test_network_repeat_preserves_every_profile_and_case(self):
        def outcomes(data):
            return {
                (mode, host, row["language"]): (row["execution"], row["outcomes"])
                for mode in ("headless", "desktop")
                for host, profiles in data[mode].items()
                for row in profiles
            }

        results = RESEARCH / "results"
        first = json.loads((results / "6c75a21.json").read_bytes())
        repeat = json.loads((results / "bcbe5ab.json").read_bytes())
        self.assertNotEqual(first["revision"], repeat["revision"])
        self.assertIs(repeat["qualified"], False)
        self.assertEqual(first["package_sha256"], repeat["package_sha256"])
        self.assertEqual(len(outcomes(repeat)), 92)
        self.assertEqual(outcomes(first), outcomes(repeat))

    def test_checksum_trial_uses_balanced_orders_and_matches_medians(self):
        data = json.loads((RESEARCH / "results/hashwiz-linux-i7-7600u.json").read_bytes())
        self.assertEqual(data["input_bytes"], 64 * 1024 * 1024)
        self.assertEqual(len(set(data["executable_sha256"].values())), 3)
        samples = data["samples"]
        self.assertEqual(len(samples), 36)
        for name, median in (("previous", 627.65), ("trial", 368.82), ("gnu", 331.39)):
            times = [s["cpu_ns"] for s in samples if s["tool"] == name]
            self.assertEqual(round(statistics.median(times) / 1e6, 2), median)
            for position in range(3):
                self.assertEqual(sum(r["tool"] == name for r in samples[position::3]), 4)

    def test_target_timings_use_pinned_inputs_and_balanced_trials(self):
        data = json.loads((RESEARCH / "results/target-checks-linux.json").read_bytes())
        matrix = {(r["repository"], r["release"]): r for r in rows("installer-matrix.tsv")}
        self.assertEqual(len(set(data["binary_sha256"].values())), 2)
        self.assertCountEqual([len(case["targets"]) for case in data["cases"]], [1, 4, 6])
        for case in data["cases"]:
            package = matrix[case["repository"], case["release"]]
            self.assertEqual(case["sha256"], package["sha256"])
            self.assertEqual(case["targets"], package["extracted_targets"].split(","))
            self.assertRegex(case["stdout_sha256"], r"^[a-f0-9]{64}$")
            self.assertCountEqual([(t["round"], t["binary"]) for t in case["samples"]],
                                  [(i, name) for i in range(1, 7) for name in ("before", "after")])
            self.assertTrue(all(t["wall_ns"] > 0 and t["cpu_ns"] > 0 for t in case["samples"]))

    def test_stream_timings_share_the_same_binaries_and_pinned_packages(self):
        results = RESEARCH / "results"
        launch = json.loads((results / "terminal-stream.json").read_bytes())
        extract = json.loads((results / "target-stream.json").read_bytes())
        self.assertEqual(launch["binary_sha256"]["baseline"], extract["binary_sha256"]["before"])
        self.assertEqual(launch["binary_sha256"]["candidate"], extract["binary_sha256"]["after"])
        pins = {(r["repository"], r["release"]): r["sha256"] for r in rows("installer-matrix.tsv")}
        self.assertEqual(launch["package_sha256"], pins["GrepWiz", "v0.2.0"])
        self.assertEqual(len(extract["cases"]), 3)
        for case in extract["cases"]:
            self.assertEqual(case["sha256"], pins[case["repository"], case["release"]])
            self.assertEqual(len(case["samples"]), 12)
        for name, median, high, rss in (("baseline", 2345, 2455, 8660), ("candidate", 1416, 1594, 8876)):
            samples = [s for s in launch["samples"] if s["binary"] == name]
            self.assertEqual([s["round"] for s in samples], list(range(1, 13)))
            self.assertEqual(round(statistics.median(s["wall_ms"] for s in samples)), median)
            self.assertEqual(round(max(s["wall_ms"] for s in samples)), high)
            self.assertEqual(max(s["max_rss_kib"] for s in samples), rss)

    def test_read_only_mcp_coverage(self):
        catalog = json.loads((RESEARCH / "results/mcp-catalog-linux.json").read_bytes())
        self.assertEqual(catalog["permissions"], "read-only")
        projects = catalog["projects"]
        matrix = rows("installer-matrix.tsv")
        self.assertEqual(set(projects), {r["repository"] for r in matrix})
        self.assertEqual({k for k, v in projects.items() if v["guide_only"]},
                         {"CoreWiz", "DesignWiz", "DocWiz"})
        self.assertEqual({k for k, v in projects.items() if not v["guide_only"] and not v["operations"]},
                         {"ApiWiz", "FileWiz", "KeyWiz", "ShellWiz", "TaskWiz"})
        self.assertEqual(sum(v["backend_available"] is True for v in projects.values()), 13)
        names = [name for v in projects.values() for name in v["operations"]]
        self.assertEqual(sorted(names), catalog["tools"])
        self.assertEqual(len(set(names)), 15)
        self.assertEqual(projects["ExeWiz"]["operations"], {"exewiz_inspect": True, "exewiz_test": True})
        self.assertTrue(all(configured is True for v in projects.values()
                            for configured in v["operations"].values()))

    def test_mcp_extractions_match_all_release_digests_and_targets(self):
        expected = [(r["repository"], r["release"], r["sha256"], target)
                    for r in rows("installer-matrix.tsv") for target in r["extracted_targets"].split(",")]
        actual = rows("mcp-installers.tsv")
        self.assertEqual([(r["repository"], r["release"], r["sha256"], r["target"]) for r in actual],
                         expected)
        for r in actual:
            self.assertEqual(r["executed"], "false")
            self.assertGreater(int(r["files"]), 0)
            self.assertGreater(int(r["bytes"]), 0)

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
