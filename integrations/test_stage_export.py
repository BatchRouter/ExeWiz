"""Exercise the transport without an engine or external dependencies."""
import argparse
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from stage_export import ENTRIES, collect_slice, godot_export, package_slice, publish_export


class StageExportTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.stage = self.root / "stage"
        self.collected = self.root / "collected"

    def test_six_target_round_trip(self):
        for target, entry in ENTRIES.items():
            with self.subTest(target=target), redirect_stdout(io.StringIO()):
                build = self.root / f"{target}-built"
                build.mkdir()
                if target.startswith("macos-"):
                    app = build / entry / "Contents"
                    app.mkdir(parents=True)
                    (app / "Info.plist").write_bytes(b"fixture")
                    executable = app / "Game"
                else:
                    executable = build / entry
                executable.write_bytes(f"{target}\n".encode())
                if os.name == "posix":
                    executable.chmod(0o755)
                relative_exe = executable.relative_to(build)
                archive = self.root / f"{target}.tar"
                publish_export(build, self.stage, target, entry)
                package_slice(argparse.Namespace(stage=self.stage, target=target, output=archive))
                collect_slice(argparse.Namespace(stage=self.collected, target=target, archive=archive))
                root = self.collected / target
                actual = root / relative_exe
                self.assertEqual(actual.read_bytes(), executable.read_bytes())
                if os.name == "posix":
                    self.assertTrue(actual.stat().st_mode & 0o100)
                self.assertEqual((self.collected / f"{target}.entry").read_text(), entry + "\n")
                with self.assertRaises(FileExistsError):
                    publish_export(build, self.stage, target, entry)

    def test_case_collision_and_private_key_are_checked_before_staging(self):
        build = self.root / "built"
        build.mkdir()
        (build / "Game.exe").write_bytes(b"main")
        (build / "private.ewiz-key").write_bytes(b"fixture")
        with self.assertRaisesRegex(ValueError, "private keys"):
            publish_export(build, self.stage, "windows-x64", "Game.exe")
        self.assertFalse(self.stage.exists())
        if os.name == "posix":
            (build / "private.ewiz-key").unlink()
            (build / "GAME.exe").write_bytes(b"another")
            with self.assertRaisesRegex(ValueError, "Case-insensitive"):
                publish_export(build, self.stage, "windows-x64", "Game.exe")

    def test_godot_adapter_uses_one_preset_and_stages_only_success(self):
        project = self.root / "godot project"
        project.mkdir()
        (project / "project.godot").touch()
        command = argparse.Namespace(project=project, stage=self.stage, target="linux-x64",
                                     godot="godot", preset="Linux Release")

        def fake_export(args, check):
            self.assertEqual(args[:6], ["godot", "--headless", "--path", str(project),
                                       "--export-release", "Linux Release"])
            self.assertFalse(check)
            Path(args[-1]).write_bytes(b"fixture")
            return argparse.Namespace(returncode=0)

        with patch("stage_export.subprocess.run", side_effect=fake_export), redirect_stdout(io.StringIO()):
            godot_export(command)
        self.assertEqual((self.stage / "linux-x64/Game").read_bytes(), b"fixture")
        self.assertEqual((self.stage / "linux-x64.entry").read_text(), "Game\n")
        command.target = "linux-arm64"
        with patch("stage_export.subprocess.run", return_value=argparse.Namespace(returncode=2)):
            with self.assertRaisesRegex(ValueError, "status 2"):
                godot_export(command)
        self.assertFalse((self.stage / "linux-arm64.entry").exists())


if __name__ == "__main__":
    unittest.main()
