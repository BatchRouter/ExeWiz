"""Refuse unbounded filesystems and reject altered S07 recovery evidence."""
import errno
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import verify_tally_capacity as storage


class CapacityTests(unittest.TestCase):
    def test_refuse_unbounded_or_wrong_filesystem_before_writing(self):
        for size, nodes in ((storage.LIMIT + 4096, 48), (storage.LIMIT, 49)):
            with tempfile.TemporaryDirectory() as work, patch.object(
                    storage, "capacity", return_value={"total": size, "inodes": nodes}):
                for mode in ("backup", "primary", "inodes"):
                    with self.assertRaisesRegex(ValueError, "volume limits"):
                        storage.exhaust(Path(work), mode)
                    self.assertFalse(list(Path(work).iterdir()))

    def test_require_the_actual_no_space_error(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            with self.assertRaisesRegex(RuntimeError, "accepted"):
                storage.verify_full(folder)
            with self.assertRaisesRegex(ValueError, "storage error"):
                storage.verify_full(folder)  # Existing probe produces EEXIST.
            with patch.object(Path, "open", side_effect=OSError(errno.ENOSPC, "full")):
                self.assertEqual(storage.verify_full(folder), errno.ENOSPC)

    @unittest.skipUnless(os.environ.get("ORBIT_CAPACITY_BINARY") and os.environ.get("ORBIT_CAPACITY_RESULTS"),
                         "Supply a local binary and recorded capacity tests")
    def test_replay_detects_wrong_recovery_and_limits(self):
        binary = Path(os.environ["ORBIT_CAPACITY_BINARY"])
        original = Path(os.environ["ORBIT_CAPACITY_RESULTS"])
        storage.replay(binary, original)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "copy"
            shutil.copytree(original, folder)
            report = folder / "capacity.json"
            for mode, field, value in (("primary", "free", 0), ("backup", "free", 4096),
                                       ("inodes", "available", 1)):
                data = json.loads((original / report.name).read_bytes())
                data["cases"][mode]["before_write"][field] = value
                report.write_text(json.dumps(data))
                with self.subTest(mode=mode), self.assertRaises(ValueError):
                    storage.replay(binary, folder)
            shutil.copyfile(original / report.name, report)
            for name, substitute in (("primary-failed.previous", "inodes-failed.previous"),
                                     ("backup-failed.png", "backup-retry.png"),
                                     ("inodes-restored.sav", "inodes-reopened.sav"),
                                     ("primary-reopened.sav", "primary-restored.sav"),
                                     ("backup.log", "reference.log")):
                shutil.copyfile(original / substitute, folder / name)
                with self.subTest(name=name), self.assertRaises(ValueError):
                    storage.replay(binary, folder)
                shutil.copyfile(original / name, folder / name)
            storage.replay(binary, folder)
