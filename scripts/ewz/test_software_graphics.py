"""Verify disposable package inputs without running any executable."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import software_graphics as graphics


class SoftwareGraphics(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.root = base / "copy"
        self.package = base / "app.ewz"
        self.driver = base / "opengl32.dll"
        self.driver.write_bytes(b"fixture")
        self.target = "windows-x64"
        pins = patch.dict(graphics.RENDERERS, {self.target: graphics.digest(self.driver)})
        pins.start()
        self.addCleanup(pins.stop)

    def prepare(self, path="app.exe", data=b"app"):
        record = {"path": path, "size": 3, "sha256": hashlib.sha256(b"app").hexdigest()}
        build = {"target": self.target, "entry": "app.exe", "files": [record]}
        manifest = {"id": "test", "name": "Test", "version": "1.0.0", "builds": [build]}
        with zipfile.ZipFile(self.package, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr(f"payload/{self.target}/{path}", data)
        self.expected = graphics.digest(self.package)

    def stage(self):
        return graphics.stage(self.package, self.expected, self.target, self.driver, self.root)

    def test_separate_project(self):
        self.prepare()
        self.assertEqual(self.stage()["sources"][0]["entry"], "app.exe")
        self.assertEqual((self.root / "app.exe").read_bytes(), b"app")
        self.assertEqual((self.root / self.driver.name).read_bytes(), b"fixture")
        self.assertEqual(graphics.digest(self.package), self.expected)

    def test_both_pins_required(self):
        self.prepare()
        self.expected = "0" * 64
        with self.assertRaises(ValueError):
            self.stage()
        self.prepare()
        self.driver.write_bytes(b"other")
        with self.assertRaises(ValueError):
            self.stage()
        self.assertFalse(self.root.exists())

    def test_incorrect_payload(self):
        self.prepare(data=b"bad")
        with self.assertRaisesRegex(ValueError, "Incorrect bytes"):
            self.stage()

    def test_missing_entry(self):
        self.prepare("other.exe")
        with self.assertRaisesRegex(ValueError, "Missing desktop"):
            self.stage()

    def test_no_traversal(self):
        self.prepare("../outside")
        with self.assertRaisesRegex(ValueError, "Invalid archive"):
            self.stage()
        self.assertFalse((self.root.parent / "outside").exists())
