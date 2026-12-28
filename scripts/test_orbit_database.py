"""Use the ordinary build's test writer for desktop database integration checks."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from orbit_database import digest, observe, verify_recovery


class RecoveryTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("ORBIT_DATABASE_TEST"), "Build orbit_database_test first")
    def test_hot_journal_and_rejected_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "record"
            observe(Path(os.environ["ORBIT_DATABASE_TEST"]), out)
            result = verify_recovery(out)
            path = out / "recovery.json"
            for key, wrong in (("schema", 1), ("lock", 0), ("rows", [[1, 2, "00"]]),
                               ("writer_exit", 0), ("retry", "0200FF07"), ("integrity", "bad")):
                path.write_text(json.dumps({**result, key: wrong}))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    verify_recovery(out)
            path.write_text(json.dumps(result))
            for name in ("dirty.db", "hot.journal", "recovered.db"):
                file = out / name
                original = file.read_bytes()
                file.write_bytes(original[:-1])
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "bytes"):
                    verify_recovery(out)
                file.write_bytes(original)
            file = out / "recovered.db"
            file.write_bytes(file.read_bytes() + b"mismatch")
            result["sha256"]["recovered.db"] = digest(file)
            path.write_text(json.dumps(result))
            with self.assertRaisesRegex(ValueError, "Replayed database differs"):
                verify_recovery(out)
