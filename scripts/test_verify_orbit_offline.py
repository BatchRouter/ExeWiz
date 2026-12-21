"""Offline compilation must start with pinned archives and no external network."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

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
