"""Cross-check the archived desktop reports and exercise negative cases."""
import csv
import json
from pathlib import Path
import unittest

from collect_desktop_launches import collect, expected, removal_steps, windows_inputs

RESULTS = Path(__file__).resolve().parents[1] / "research/results"


def log_event(target, product, version, digest):
    pair = [{"launch": action, "executable": "sample", "width": 640, "height": 480}
            for action in ("first", "repeat")]
    record = {"target": target, "product": product, "version": version,
              "sha256": digest, "observations": pair}
    return "2026-12-21T18:51:00.0000000Z WINDOW " + json.dumps(record)


class DesktopLaunches(unittest.TestCase):
    def test_collection_requires_real_pairs_and_matching_removal_lines(self):
        target = "linux-arm64"
        log = []
        for name, (version, digest) in expected(target).items():
            log.append(log_event(target, name, version, digest))
            action = "install, remove" if name == "StartWiz" else "install, CLI help, remove"
            log.append(f"PASS {target} {name} {version} {action}")
        self.assertEqual(len(collect(log, target)), 5)
        for invalid in [log[:-1], log + log, log[2:], [log[0], log[3], *log[2:]]]:
            with self.assertRaises(ValueError):
                collect(invalid, target)
        for old, new in [('640', '15'), ('"repeat"', '"first"'), ('"sample"', '"/tmp/sample"'),
                         ('linux-arm64', 'linux-x64'), ('"sha256": "', '"sha256": "bad')]:
            with self.subTest(field=old), self.assertRaises(ValueError):
                collect([log[0].replace(old, new), *log[1:]], target)

    def test_software_renderer_results_are_separate(self):
        target = "windows-arm64"
        log = []
        renderer = "fdb38fcf926c19fa02d0b6fb6280d554243bfea772deef0534dffe423afaa6f1"
        for name, (version, digest) in expected(target).items():
            exe, exe_hash = windows_inputs(target)[name]
            event = json.loads(log_event(target, name, version, digest).split("WINDOW ")[1])
            for item in event["observations"]:
                item["executable"] = exe
            event.update(sha256="2" * 64, base_sha256=digest, executable_sha256=exe_hash,
                         renderer_sha256=renderer)
            log.extend([f"PASS {target} {name} {version} {removal_steps(name)}",
                        "MESA_WINDOW " + json.dumps(event), f"MESA_PASS {target} {name} {version} install, remove"])
        rows = collect(log, target, mesa=True)
        self.assertEqual(len(rows), 5)
        with self.assertRaisesRegex(ValueError, "reported a failure"):
            collect(log + ["FAIL CopyWiz: directory still in use"], target, mesa=True)
        history = ["PASS GrepWiz/v0.1.0/GrepWiz-Setup.ewz checksum only",
                   f"PASS {target} StartWiz 0.2.0 install, CLI help, remove",
                   f"PASS {target} DocWiz 0.2.1 install, remove"]
        self.assertEqual(collect(log + history, target, mesa=True), rows)
        with self.assertRaises(ValueError):
            collect(log + [log[0]], target, mesa=True)
        with self.assertRaises(ValueError):
            collect(log, target)
        for bad in [log[1:], log[:-1], [line.replace(renderer, "a" * 64) for line in log],
                    [line.replace("480", "149") for line in log], [line.replace(exe_hash, "b" * 64) for line in log]]:
            with self.assertRaises(ValueError):
                collect(bad, target, mesa=True)

    def test_windows_baseline_preserves_the_failed_observations(self):
        with (RESULTS / "windows-first.tsv").open(encoding="utf-8") as file:
            rows = list(csv.DictReader(file, delimiter="\t"))
        self.assertEqual(len(rows), 22)
        self.assertEqual(sum(row["result"] == "no-window" for row in rows), 19)
        for target in ("windows-arm64", "windows-x64"):
            self.assertEqual(windows_inputs(target).keys(), expected(target).keys())
        for row in rows:
            self.assertEqual((row["version"], row["sha256"]), expected(row["target"])[row["product"]])
            self.assertRegex(row["executable_sha256"], "^[a-f0-9]{64}$")
            if row["result"] != "no-window":
                self.assertEqual(row["result"], "undersized")
                self.assertEqual(row["first_height"], "149")
                self.assertEqual(row["repeat_height"], "149")

    def test_incomplete_windows_job_preserves_both_failures(self):
        target = "windows-x64"
        pins = expected(target)
        inputs = windows_inputs(target)
        with (RESULTS / "windows-mesa-partial.tsv").open(encoding="utf-8") as file:
            rows = list(csv.DictReader(file, delimiter="\t"))
        self.assertCountEqual([row["product"] for row in rows], pins.keys())
        failures = {"DiskWiz": "cleanup-failed", "SearchWiz": "exit-failed"}
        for row in rows:
            name = row["product"]
            self.assertEqual(row["target"], target)
            self.assertEqual((row["version"], row["sha256"]), pins[name])
            self.assertEqual((row["executable"], row["executable_sha256"]), inputs[name])
            self.assertEqual(row["result"], failures.get(name, "passed"))
            if name == "SearchWiz":
                self.assertFalse(row["variant_sha256"] or row["first_width"])
            else:
                self.assertRegex(row["variant_sha256"], "^[a-f0-9]{64}$")
                self.assertNotEqual(row["variant_sha256"], row["sha256"])
                for launch in ("first", "repeat"):
                    self.assertGreaterEqual(int(row[launch + "_width"]), 200)
                    self.assertGreaterEqual(int(row[launch + "_height"]), 240)

    def test_archived_software_renderer_results_are_bound_to_the_executable(self):
        archives = sorted(RESULTS.glob("mesa-windows-*.tsv"))
        self.assertTrue(archives)
        for path in archives:
            target = path.stem.removeprefix("mesa-")
            records = []
            with path.open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file, delimiter="\t"))
            for row in rows:
                name, version = row["product"], row["version"]
                self.assertEqual(row["target"], target)
                self.assertEqual(row["removed"], "yes")
                pair = [{"launch": action, "executable": row["executable"],
                         "width": int(row[action + "_width"]), "height": int(row[action + "_height"])}
                        for action in ("first", "repeat")]
                event = dict(row, base_sha256=row["sha256"], sha256=row["variant_sha256"], observations=pair)
                records.extend([f"PASS {target} {name} {version} {removal_steps(name)}",
                                "MESA_WINDOW " + json.dumps(event), f"MESA_PASS {target} {name} {version} install, remove"])
            collected = collect(records, target, mesa=True)
            self.assertEqual([[str(cell) for cell in line] for line in collected],
                             [list(row.values()) for row in rows])

    def test_archived_windows_match_the_pinned_release_matrix(self):
        archives = sorted(RESULTS.glob("reopen-*.tsv"))
        self.assertTrue(archives)
        for path in archives:
            with self.subTest(file=path.name), path.open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file, delimiter="\t"))
                target = path.stem.removeprefix("reopen-")
                pins = expected("linux-x64" if target == "local" else target)
                self.assertCountEqual([row["product"] for row in rows], pins.keys())
                for row in rows:
                    self.assertEqual(row["target"], "linux-x64" if target == "local" else target)
                    self.assertEqual((row["version"], row["sha256"]), pins[row["product"]])
                    self.assertEqual(row["removed"], "yes")
                    for launch in ("first", "repeat"):
                        self.assertGreaterEqual(int(row[launch + "_width"]), 200)
                        self.assertGreaterEqual(int(row[launch + "_height"]), 120)
