import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from release import build


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.dist = self.base / "dist"
        self.dist.mkdir()
        self.sums = self.dist / "SHA256SUMS"
        pins = json.loads((build.apps.BASE / "releases.json").read_bytes())
        self.inputs = {}
        for target, asset in pins["GrepWiz"]["targets"].items():
            file = asset["file"].replace("0.2.0", "1.2.3")
            (self.dist / file).write_text(target)
            self.inputs[file] = build.digest(self.dist / file)
        self.write_sums()

    def write_sums(self):
        self.sums.write_text("".join(f"{sha}  {name}\n" for name, sha in self.inputs.items()))

    def test_require_the_matching_tag(self):
        cargo = self.base / "Cargo.toml"
        for section in ("package", "workspace.package"):
            cargo.write_text(f'[{section}]\nversion = "1.2.3"\n')
            self.assertEqual(build.version_from_cargo(cargo, "v1.2.3"), "1.2.3")
            with self.assertRaises(ValueError):
                build.version_from_cargo(cargo, "v1.2.4")

    def test_reject_changed_bytes_duplicates_and_extra_files(self):
        first = next(iter(self.inputs))
        path = self.dist / first
        self.sums.write_text(self.sums.read_text() * 2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            build.checked_files(self.dist, self.sums.name)
        self.write_sums()
        extra = self.dist / "extra"
        extra.write_text("extra")
        with self.assertRaisesRegex(ValueError, "differs"):
            build.checked_files(self.dist, self.sums.name)
        extra.unlink()
        extra.symlink_to(path)
        with self.assertRaisesRegex(ValueError, "ordinary"):
            build.checked_files(self.dist, self.sums.name)
        extra.unlink()
        path.write_text("changed")
        with self.assertRaisesRegex(ValueError, "Incorrect"):
            build.assemble("GrepWiz", self.dist, "1.2.3")

    def test_missing_target_or_stale_version_stops_before_downloading(self):
        with patch.object(build.apps, "fetch") as fetch:
            with self.assertRaisesRegex(ValueError, "Missing"):
                build.assemble("GrepWiz", self.dist, "0.2.0")
            first = next(iter(self.inputs))
            (self.dist / first).unlink()
            del self.inputs[first]
            self.write_sums()
            with self.assertRaisesRegex(ValueError, "Missing"):
                build.assemble("GrepWiz", self.dist, "1.2.3")
            fetch.assert_not_called()

    def test_use_the_new_archives_and_replace_only_the_checksum_list(self):
        def pack(name, pin, ewiz, work, cache):
            self.assertEqual(pin["version"], "v1.2.3")
            self.assertEqual(set(pin["targets"]), build.apps.platforms(name))
            for target, asset in pin["targets"].items():
                path = cache / name / pin["version"] / asset["file"]
                self.assertEqual(path.read_text(), target)
                self.assertEqual(asset["sha256"], self.inputs[path.name])
            (work / "GrepWiz-Setup.ewz").write_bytes(b"fixture")

        with patch.object(build.apps, "fetch"), patch.object(build.apps, "extract"), \
                patch.object(build.apps, "build", side_effect=pack):
            build.assemble("GrepWiz", self.dist, "1.2.3")
        expected = self.inputs | {"GrepWiz-Setup.ewz": build.digest(self.dist / "GrepWiz-Setup.ewz")}
        self.assertEqual(build.checked_files(self.dist, "SHA256SUMS"), expected)
        with self.assertRaisesRegex(ValueError, "replace"):
            build.assemble("GrepWiz", self.dist, "1.2.3")

    def test_pack_failure_preserves_inputs(self):
        original = self.sums.read_bytes()
        with patch.object(build.apps, "fetch"), patch.object(build.apps, "extract"), \
                patch.object(build.apps, "build", side_effect=RuntimeError("test failed")):
            with self.assertRaisesRegex(RuntimeError, "test failed"):
                build.assemble("GrepWiz", self.dist, "1.2.3")
        self.assertFalse((self.dist / "GrepWiz-Setup.ewz").exists())
        self.assertEqual(self.sums.read_bytes(), original)

    def test_resource_releases_require_every_original_download(self):
        for name, files in {
            "CoreWiz": {"wiz-mounts-1.2.3.crate"},
            "DesignWiz": {"DesignWiz-gallery-1.2.3.zip", "Wiz-Sunset-1.2.3.zip",
                          "batchrouter-designwiz-1.2.3.tgz"},
            "DocWiz": {"docwiz-v1.2.3.zip"},
        }.items():
            with self.subTest(name=name):
                sources = build.resource_files(name, "1.2.3", files)
                self.assertTrue(set(sources.values()) <= files)
                for file in files:
                    with self.assertRaises(ValueError):
                        build.resource_files(name, "1.2.3", files - {file})
                with self.assertRaises(ValueError):
                    build.resource_files(name, "1.2.4", files)
                with self.assertRaises(ValueError):
                    build.resource_files(name, "1.2.3", files | {"extra"})
