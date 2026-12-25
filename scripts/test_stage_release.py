from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from stage_release import MANUAL, RESEARCH, digest, stage


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.incoming = self.root / "incoming"
        self.output = self.root / "dist"
        (self.root / "Cargo.toml").write_text('[package]\nversion = "1.2.3"\n')
        for script in ("install.sh", "install.ps1"):
            (self.root / script).write_bytes(b"fixture")
        for system, suffixes in (("windows", ["-setup.exe"]), ("linux", [".deb", ".rpm"]),
                                 ("macos", [".dmg"])):
            for arch in ("x64", "arm64"):
                target = f"{system}-{arch}"
                stem = "ExeWiz-1.2.3-" + target
                kit = self.incoming / ("ExeWiz-" + target)
                installer = self.incoming / ("installer-" + target)
                kit.mkdir(parents=True)
                installer.mkdir()
                archive = kit / (stem + (".zip" if system == "windows" else ".tar.gz"))
                archive.write_bytes(b"archive")
                (kit / MANUAL).write_bytes(b"manual")
                (kit / "SHA256SUMS").write_text(f"{digest(archive)}  {archive.name}\n")
                for suffix in suffixes:
                    (installer / (stem + suffix)).write_bytes(b"installer")

        # Model only the tracked files needed by this small release fixture.
        tracked = ["Cargo.toml", "install.sh", "install.ps1"]
        self.entries = {path: (self.root / path).read_bytes() for path in tracked}
        self.entries[MANUAL] = b"manual"
        sdk = self.root / "sdk/conformance"
        sdk.mkdir(parents=True)
        for folder, pins in (("tally", "SHA256SUMS"), ("suite", "SUITE-SHA256SUMS")):
            lines = []
            for n in range(8):
                name = f"sample-{n}.ewz"
                self.entries[f"samples/{folder}/{name}"] = b"fixture"
                lines.append(f"{digest(self.root / 'install.sh')}  {name}\n")
            (sdk / pins).write_bytes("".join(lines).encode())
        self.archive = self.incoming / "ExeWiz-Research" / RESEARCH
        self.archive.parent.mkdir()
        self.write_archive()

        def git(command, **kwargs):
            if command == ["git", "rev-parse", "HEAD"]:
                return "1" * 40
            self.assertEqual(command, ["git", "ls-files", "-z"])
            return "\0".join(tracked).encode()

        self.enterContext(patch("stage_release.subprocess.check_output", side_effect=git))

    def write_archive(self, prefix="ExeWiz-1111111/", link=None):
        with ZipFile(self.archive, "w") as bundle:
            for path, data in self.entries.items():
                entry = ZipInfo(prefix + path)
                entry.external_attr = (0o120777 if path == link else 0o100644) << 16
                bundle.writestr(entry, data)

    def test_mixed_or_incomplete_research_is_rejected(self):
        for path in [MANUAL, "samples/suite/sample-1.ewz", "install.sh"]:
            with self.subTest(path=path):
                data = self.entries.pop(path)
                self.write_archive()
                with self.assertRaisesRegex(ValueError, "Missing archive file"):
                    stage(self.root, self.incoming, self.output)
                self.entries[path] = b"changed"
                self.write_archive()
                with self.assertRaisesRegex(ValueError, "Incorrect archive bytes"):
                    stage(self.root, self.incoming, self.output)
                self.entries[path] = data
        for options in ({"prefix": "ExeWiz-2222222/"}, {"link": "install.sh"}):
            self.write_archive(**options)
            with self.assertRaisesRegex(ValueError, "Unexpected archive entry"):
                stage(self.root, self.incoming, self.output)
        self.assertFalse(self.output.exists())

    def test_complete_download_set_and_no_overwrite(self):
        stage(self.root, self.incoming, self.output)
        self.assertEqual(len(list(self.output.iterdir())), 19)
        manifest = (self.output / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(manifest), 18)
        for line in manifest:
            sha, name = line.split("  ")
            self.assertEqual(sha, digest(self.output / name))
        with self.assertRaises(FileExistsError):
            stage(self.root, self.incoming, self.output)

    def test_reject_partial_or_mixed_builds(self):
        for path, data in (
            ("ExeWiz-windows-x64/" + MANUAL, b"other"),
            ("ExeWiz-macos-arm64/ExeWiz-1.2.3-macos-arm64.tar.gz", b"changed"),
            ("installer-linux-x64/ExeWiz-1.2.3-linux-x64.rpm", b""),
            ("installer-linux-arm64/diagnostics.log", b"unexpected"),
        ):
            with self.subTest(path=path):
                file = self.incoming / path
                original = file.read_bytes() if file.exists() else None
                file.write_bytes(data)
                with self.assertRaises(ValueError):
                    stage(self.root, self.incoming, self.output)
                self.assertFalse(self.output.exists())
                if original is None:
                    file.unlink()
                else:
                    file.write_bytes(original)
