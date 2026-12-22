"""Check the inventory against a real source archive layout and small synthetic executables."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from orbit import stage_project
from orbit_build_checks import digest, write_json
from orbit_repro import compare, verify


class ReproTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        archive = self.root / "Orbit-cpp.ewz"
        with ZipFile(archive, "w") as stream:
            stream.writestr("manifest.json", json.dumps(dict(format="ewz-project-lab-1", files={})))
        self.pin = digest(archive)
        for side in ("direct", "packaged"):
            folder = self.root / side
            app = folder / "app"
            (app / "assets").mkdir(parents=True)
            for name in ("limit.txt", "orbit.fs", "orbit.vs", "planet.png"):
                (app / "assets" / name).write_bytes(b"fixture")
            image = bytearray(512)
            image[:2] = b"MZ"
            struct.pack_into("<I", image, 60, 64)
            image[64:68] = b"PE\0\0"
            struct.pack_into("<HH12xHH", image, 68, 0x8664, 1, 112, 2)
            struct.pack_into("<H", image, 88, 0x20B)
            struct.pack_into("<I", image, 104, 0x1000)
            struct.pack_into("<III12xI", image, 212, 0x1000, 256, 256, 0x20000000)
            (app / "orbit.exe").write_bytes(image)
            (app / "orbit_extension.dll").write_bytes(b"fixture")
            write_json(folder / "sources.json", {})
            write_json(folder / "native.json", dict(name="orbit.exe", target="windows-x64",
                                                     sha256=digest(app / "orbit.exe")))
        self.report = self.root / "reproducibility.json"
        write_json(self.report, compare(self.root, self.pin))
        self.app = self.root / "packaged/app"

    def test_compare_headers_and_code_without_normalizing(self):
        self.assertEqual(verify(self.root, self.pin), 6)
        exe = self.app / "orbit.exe"
        for offset in (72, 299):
            image = bytearray(exe.read_bytes())
            image[offset] ^= 1
            exe.write_bytes(image)
            write_json(self.app.parent / "native.json", dict(name=exe.name, target="windows-x64",
                                                              sha256=digest(exe)))
            result = compare(self.root, self.pin)
            self.assertEqual(result["differences"], ["orbit.exe"])
            write_json(self.report, result)
            with self.assertRaisesRegex(ValueError, "Different application files"):
                verify(self.root, self.pin)

    def test_changed_dll_extra_file_and_missing_asset(self):
        (self.app / "orbit_extension.dll").write_bytes(b"changed")
        (self.app / "unexpected").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "comparison changed"):
            verify(self.root, self.pin)
        self.assertEqual(compare(self.root, self.pin)["differences"], ["orbit_extension.dll", "unexpected"])
        (self.app / "assets/planet.png").unlink()
        with self.assertRaisesRegex(ValueError, "Incomplete application assets"):
            verify(self.root, self.pin)

    def test_wrong_package(self):
        with self.assertRaisesRegex(ValueError, "reviewed digest"):
            verify(self.root, "0" * 64)

    def test_staging_rejects_stale_objects_and_uses_extracted_source(self):
        stage = self.root / "private build"
        stage.mkdir()
        (stage / "old.obj").write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            stage_project(self.app, stage)
        self.assertEqual((stage / "old.obj").read_bytes(), b"old")
        fresh = self.root / "fresh"
        stage_project(self.app, fresh)
        self.assertEqual((fresh / "orbit.exe").read_bytes(), (self.app / "orbit.exe").read_bytes())
        self.assertFalse((fresh / "old.obj").exists())
