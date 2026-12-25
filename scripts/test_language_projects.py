"""Keep the SDK inventory, independent test apps and release claims in sync."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from build_test_apps import HISTORY, LANGUAGES, ROOT, hosted, planned_projects


class LanguageProjects(unittest.TestCase):
    def test_inventory(self):
        sdk = ROOT / "sdk"
        index = (sdk / "README.md").read_text(encoding="utf-8")
        rows = json.loads((sdk / "languages.json").read_bytes())["languages"]
        self.assertEqual(len({name.casefold() for name in rows}), len(rows))
        self.assertFalse({"sql", "graphql", "svg", "html", "glsl", "json", "dockerfile",
                          "befunge", "brainfuck", "dogescript", "lolcode", "omgrofl"} & rows.keys())
        for row in rows.values():
            self.assertIn(row["category"], ("programming", "additional"))
            self.assertTrue(row["graphics_trial"]["url"].startswith("https://"))
            self.assertTrue(row["graphics_trial"]["name"])
        ids = [row["id"] for row in rows.values() if row["id"] is not None]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual({key for key, row in rows.items() if row["status"] == "Shared renderer"},
                         set(LANGUAGES))
        for key, row in rows.items():
            self.assertRegex(key, "^[a-z0-9][a-z0-9-]*$")
            path = sdk / key / "README.md"
            self.assertIn(f"]({key}/README.md)", index)
            self.assertTrue(path.read_text(encoding="utf-8").startswith(f"# {row['name']}\n\n{row['status']}."))
        with (ROOT / "tests/apps/planned.tsv").open(encoding="utf-8") as file:
            planned = [r["folder"] for r in csv.DictReader(file, delimiter="\t")]
        self.assertTrue(all(rows[key]["status"] == ("Example only" if key == "lua" else "Proposed") for key in planned))
        with tempfile.TemporaryDirectory() as work:
            planned_projects(Path(work))
            self.assertCountEqual([p.name for p in (Path(work) / "Planned").iterdir()], planned)

    def test_copied_helpers_and_app_contract(self):
        for key, label in LANGUAGES.items():
            project = ROOT / "tests/apps" / key
            with self.subTest(language=label):
                for helper in (ROOT / "sdk" / key).iterdir():
                    if helper.name == "README.md":
                        continue
                    copy, = project.rglob(helper.name)
                    self.assertEqual(copy.read_text(encoding="utf-8"), helper.read_text(encoding="utf-8"))
                self.assertEqual((project / "assets/counter/limit.txt").read_text(), "999\n")
                self.assertEqual(json.loads((project / "tests/cases.json").read_bytes())[-1], [42, "unknown", None])
                self.assertTrue((project / "tests/verify.py").is_file())
                self.assertTrue((project / "README.md").is_file())

    def test_hosted_results_are_bound_to_the_package(self):
        history = json.loads(HISTORY.read_bytes())
        for lang, sha in history["package_sha256"].items():
            current = hosted(history, lang, sha)
            self.assertTrue(current["same_package"])
            previous = hosted(history, lang, "0" * 64)
            self.assertFalse(previous["same_package"])
            self.assertEqual(previous["package_sha256"], sha)
            for mode in ("headless", "desktop"):
                self.assertEqual(len(current[mode]), 6)
                self.assertEqual(sum("unavailable" in row for row in current[mode].values()),
                                 2 if lang == "java" else 0)
