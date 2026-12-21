from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from stage_release import MANUAL, digest, stage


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

    def test_complete_download_set_and_no_overwrite(self):
        stage(self.root, self.incoming, self.output)
        self.assertEqual(len(list(self.output.iterdir())), 18)
        manifest = (self.output / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(manifest), 17)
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
