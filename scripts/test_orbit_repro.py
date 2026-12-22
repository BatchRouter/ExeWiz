"""Check the inventory against a real source archive layout and small synthetic executables."""
import json
import os
from pathlib import Path
import struct
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import orbit
from orbit import build_workspace, stage_project
from orbit_windows_rebuild import compare_jobs
from orbit_build_checks import digest, write_json
from orbit_repro import compare, verify


class SourcePreflightTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source tree"
        stage_project(orbit.SOURCE, self.source)
        self.pin = orbit.pinned()

    def test_exact_staged_tree_before_toolchain(self):
        out = self.root / "direct"

        def stop(project, folder):
            self.assertEqual((project, folder), (self.source / "desktop", out))
            sources = json.loads((out / "sources.json").read_bytes())
            proof = json.loads((out / "preflight.json").read_bytes())
            self.assertEqual(sources, orbit.fingerprint(orbit.SOURCE))
            self.assertEqual(proof["package_sha256"], self.pin)
            self.assertEqual(proof["files"], len(sources))
            raise RuntimeError("reached the ordinary toolchain")

        with patch.object(orbit, "desktop_test", stop), self.assertRaisesRegex(RuntimeError, "ordinary toolchain"):
            orbit.build(self.source, "desktop", out, None, self.pin)

    def test_mismatch_stops_every_target_before_configuration(self):
        original = self.source / "README.md"
        original.write_bytes(original.read_bytes().replace(b"\n", b"\r\n"))
        with patch.object(orbit.sp, "run") as child, patch.object(orbit, "desktop_test") as desktop:
            for target in ("desktop", "android", "ios"):
                out = self.root / target
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, "reviewed digest"):
                    orbit.build(self.source, target, out, None, self.pin)
                self.assertFalse((out / "preflight.json").exists())
            desktop.assert_not_called()
            child.assert_not_called()

    def test_path_case_extra_input_and_wrong_pin(self):
        readme = self.source / "README.md"
        readme.rename(self.source / "stage.txt")
        (self.source / "stage.txt").rename(self.source / "readme.md")
        with self.assertRaisesRegex(ValueError, "reviewed digest"):
            orbit.reviewed_sources(self.source, self.pin)
        (self.source / "readme.md").rename(self.source / "stage.txt")
        (self.source / "stage.txt").rename(readme)
        with self.assertRaisesRegex(ValueError, "reviewed digest"):
            orbit.reviewed_sources(self.source, "0" * 64)
        (self.source / "new.txt").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "reviewed digest"):
            orbit.reviewed_sources(self.source, self.pin)

    @unittest.skipIf(os.name == "nt", "Creating links may require Windows developer mode")
    def test_link_to_identical_source_is_rejected(self):
        readme = self.source / "README.md"
        readme.unlink()
        readme.symlink_to(orbit.SOURCE / "README.md")
        with self.assertRaisesRegex(ValueError, "ordinary source files"):
            orbit.reviewed_sources(self.source, self.pin)

    def test_edited_checkout_never_reaches_build_or_packer(self):
        (self.source / "core/model.cpp").unlink()
        with patch.object(orbit, "SOURCE", self.source), patch.object(orbit, "build") as build, \
                patch.object(orbit.sp, "run") as child, patch("sys.argv", ["orbit.py", "desktop", str(self.root / "out")]):
            with self.assertRaisesRegex(ValueError, "reviewed digest"):
                orbit.main()
            build.assert_not_called()
            child.assert_not_called()

    def test_packer_cannot_choose_its_own_pin(self):
        def substitute(argv, check):
            self.assertEqual(argv[1:3], ["lab", "pack-project"])
            argv[-1].write_bytes(b"substitute")

        with patch.object(orbit, "SOURCE", self.source), patch.object(orbit, "build") as build, \
                patch.object(orbit.sp, "run", side_effect=substitute) as child, \
                patch("sys.argv", ["orbit.py", "desktop", str(self.root / "out")]):
            with self.assertRaisesRegex(ValueError, "Package differs from reviewed digest"):
                orbit.main()
            build.assert_called_once()
            child.assert_called_once()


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

    def test_build_workspace_never_reuses_an_existing_tree(self):
        stage = self.root / "stage"
        with self.assertRaisesRegex(RuntimeError, "interrupt"):
            with build_workspace(self.root, True) as temp:
                self.assertEqual(temp, stage)
                (stage / "sample").write_text("unfinished")
                raise RuntimeError("interrupt")
        self.assertFalse(stage.exists())
        with build_workspace(self.root, True) as fresh:
            self.assertEqual(list(fresh.iterdir()), [])
            with self.assertRaises(FileExistsError):
                with build_workspace(self.root, True):
                    self.fail("reused an active directory")
            self.assertTrue(fresh.is_dir())
        with build_workspace(self.root, False) as private:
            self.assertTrue(private.is_dir())
            self.assertNotEqual(private, stage)
        self.assertFalse(private.exists())

    def test_independent_windows_repeat_and_moved_control(self):
        def replay():
            return compare_jobs(self.root, self.root, "windows-x64", self.pin, {})

        for side in ("direct", "packaged", "repeat", "moved"):
            folder = self.root / side
            independent = side in ("repeat", "moved")
            if independent:
                shutil.copytree(self.root / "direct", folder)
                (folder / "count.txt").write_bytes(b"42\r\n")
            write_json(folder / "workspace.json", dict(
                root_sha256=("b" if side == "moved" else "a") * 64, revision="a" * 40,
                run="1", attempt="1", job="rebuild_windows" if independent else "compare"))
            (folder / "toolchain.txt").write_bytes(b"MSVC 123")
            (folder / "orbit.map").write_bytes(b"?A0x01234567" if side != "moved" else b"?A0x01234568")
        self.assertEqual(replay()["changed_identifiers"], 1)
        for file, data in [("toolchain.txt", b"MSVC 321"), ("orbit.map", b"?A0x12345678"),
                           ("app/orbit_extension.dll", b"changed"), ("count.txt", b"43\n"),
                           ("sources.json", b'{"missing":"value"}')]:
            path = self.root / "repeat" / file
            original = path.read_bytes()
            path.write_bytes(data)
            with self.subTest(file=file), self.assertRaises(ValueError):
                replay()
            path.write_bytes(original)
        for side, field, value in [("repeat", "job", "compare"), ("repeat", "root_sha256", "c"*64),
                                   ("moved", "root_sha256", "a"*64), ("repeat", "run", "2"),
                                   ("packaged", "revision", "b"*40)]:
            path = self.root / side / "workspace.json"
            original = json.loads(path.read_bytes())
            write_json(path, {**original, field: value})
            with self.subTest(field=field), self.assertRaises(ValueError):
                replay()
            write_json(path, original)
        (self.root / "moved/app/orbit_extension.dll").write_bytes(b"other")
        self.assertEqual(replay()["moved_differences"], ["orbit_extension.dll"])
