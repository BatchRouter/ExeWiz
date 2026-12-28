"""Offline compilation must start with pinned archives and no external network."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from orbit_build_checks import source_identity
import verify_orbit_offline as driver


class OfflineTests(unittest.TestCase):
    def test_require_exact_hash_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "library.tar"
            cmake = Path(tmp) / "CMakeLists.txt"
            archive.write_bytes(b"fixture")
            pin = sha256(b"fixture").hexdigest()
            cmake.write_text(f"URL_HASH SHA256={pin}\n")
            self.assertEqual(driver.verify_dependency(cmake, archive), pin)
            archive.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Unexpected dependency"):
                driver.verify_dependency(cmake, archive)
            archive.write_bytes(b"fixture")
            cmake.write_text(f"URL_HASH SHA256={pin}\n" * 2)
            with self.assertRaisesRegex(ValueError, "Unexpected dependency"):
                driver.verify_dependency(cmake, archive)

    def test_refuse_shared_namespace_or_extra_interface(self):
        for current, interfaces in (("old", [(1, "lo")]), ("new", [(1, "lo"), (2, "eth0")])):
            with self.subTest(current=current), patch.object(driver.os, "readlink", return_value=current), \
                    patch.object(driver.socket, "if_nameindex", return_value=interfaces), \
                    self.assertRaisesRegex(ValueError, "isolated network"):
                driver.isolated(None, None, "old")

    def test_refuse_changed_tls_archive_before_extracting_any_dependency(self):
        from argparse import Namespace

        def export(source):
            for file, payload in (("desktop/CMakeLists.txt", b"graphics"),
                                  ("core/sqlite.cmake", b"database"), ("core/tls.cmake", b"tls")):
                path = source / file
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(f"URL_HASH SHA256={sha256(payload).hexdigest()}\n")
            _, proof = source_identity(source)
            return "revision", proof["package_sha256"]

        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            args = Namespace(raylib=folder / "ray", sqlite=folder / "db", mbedtls=folder / "tls")
            args.raylib.write_bytes(b"graphics")
            args.sqlite.write_bytes(b"database")
            args.mbedtls.write_bytes(b"tls changed")
            with patch.object(driver, "export_head", side_effect=export), \
                    patch.object(driver.os, "readlink", return_value="separate"), \
                    patch.object(driver.socket, "if_nameindex", return_value=[(1, "lo")]), \
                    patch.object(driver.tarfile, "open") as extract, patch.object(driver.sp, "run") as process:
                with self.assertRaisesRegex(ValueError, "Unexpected dependency archive for tls.cmake"):
                    driver.isolated(args, folder, "original")
                extract.assert_not_called()
                process.assert_not_called()
                self.assertFalse((folder / "inputs.json").exists())
