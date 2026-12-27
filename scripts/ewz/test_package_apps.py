"""Small synthetic archives exercise packaging without running applications."""
from io import BytesIO
import json
from pathlib import Path
import plistlib
import tarfile
from tempfile import TemporaryDirectory
import unittest
import zipfile

import package_apps as apps


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))

    def test_exewiz_minimal_and_legacy_kits(self):
        for legacy in (False, True):
            root = self.base / str(legacy)
            root.mkdir()
            (root / "ewiz").write_bytes(b"cli")
            (root / "ExeWiz").write_bytes(b"desktop")
            if legacy:
                for demo in ("VisitCounter", "Orbit", "Orbit-Setup", "HelloWasi"):
                    (root / (demo + ".ewz")).write_bytes(b"demo")
            self.assertEqual(apps.stage("ExeWiz", "0.5.1", "linux-x64", root), "ExeWiz")
            self.assertEqual((root / "ewz-cli").read_bytes(), b"cli")
            self.assertEqual(list(root.glob("*.ewz")), [])

    def test_pins_cover_the_supported_platforms(self):
        pins = json.loads((apps.BASE / 'releases.json').read_bytes())
        apps.validate(pins)
        self.assertEqual(sum(len(p['targets']) for p in pins.values()), 63)
        pins['TaskWiz']['targets'].pop('linux-x64')
        with self.assertRaises(ValueError):
            apps.validate(pins)

    def test_cache_requires_exact_size_and_hash(self):
        cache = self.base / 'TestWiz/v1.0.0'
        cache.mkdir(parents=True)
        (cache / 'build.zip').write_bytes(b'changed')
        for length in (7, 8):
            pin = {'file': 'build.zip', 'sha256': '0' * 64, 'size': length}
            with self.assertRaises(ValueError):
                apps.fetch('TestWiz', 'v1.0.0', pin, self.base, self.base)

    def test_unsafe_archive_members_and_case_collisions(self):
        for index, name in enumerate(('../escape', '/absolute', 'folder\\item', 'bad:stream',
                                      'aux.txt', 'trailing.', 'COMMAND')):
            archive = self.base / 'build.zip'
            with zipfile.ZipFile(archive, 'w') as package:
                package.writestr('command', b'first')
                package.writestr(name, b'second')
            with self.assertRaises(ValueError, msg=name):
                apps.extract(archive, self.base / str(index))
        self.assertFalse((self.base / 'escape').exists())

    def test_tar_aliases_become_independent_files(self):
        archive = self.base / 'build.tar.gz'
        with tarfile.open(archive, 'w:gz') as package:
            member = tarfile.TarInfo('app')
            member.size = 3
            member.mode = 0o755
            package.addfile(member, BytesIO(b'abc'))
            alias = tarfile.TarInfo('cli')
            alias.type, alias.linkname = tarfile.SYMTYPE, 'app'
            package.addfile(alias)
        root = self.base / 'out'
        apps.extract(archive, root)
        self.assertFalse((root / 'cli').is_symlink())
        self.assertEqual((root / 'cli').read_bytes(), b'abc')

    def test_matching_foreground_and_desktop_entries(self):
        for target in apps.platforms('TaskWiz'):
            root = self.base / target
            root.mkdir()
            suffix = '.exe' if target.startswith('windows') else ''
            (root / ('taskwiz' + suffix)).write_bytes(b'window')
            (root / ('twz' + suffix)).write_bytes(b'command')
            entry = apps.stage('TaskWiz', '0.1.0', target, root)
            self.assertEqual((root / ('ewz-cli' + suffix)).read_bytes(), b'command')
            if target.startswith('macos'):
                info = root / entry / 'Contents/Info.plist'
                self.assertEqual(plistlib.loads(info.read_bytes())['CFBundleExecutable'], 'taskwiz-desktop')
                window = info.parent / 'MacOS/taskwiz-desktop'
            else:
                self.assertEqual(entry, 'taskwiz-desktop' + suffix)
                window = root / entry
            self.assertEqual(window.read_bytes(), b'window')

    def test_missing_or_preexisting_command_is_rejected(self):
        (self.base / 'taskwiz').touch()
        with self.assertRaises(ValueError):
            apps.stage('TaskWiz', '0.1.0', 'linux-x64', self.base)
        (self.base / 'twz').touch()
        (self.base / 'ewz-cli').touch()
        with self.assertRaises(ValueError):
            apps.stage('TaskWiz', '0.1.0', 'linux-x64', self.base)

    def test_shell_opens_only_as_preview(self):
        (self.base / 'ShellWiz.exe').touch()
        entry = apps.stage('ShellWiz', '0.1.13', 'windows-x64', self.base)
        self.assertEqual(entry, 'ShellWiz-Preview.exe')


if __name__ == '__main__':
    unittest.main()
