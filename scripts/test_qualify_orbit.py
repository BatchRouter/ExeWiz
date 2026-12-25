from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import qualify_orbit as q


class Qualification(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(q.catalog()), 83)
        self.assertEqual(q.CHECKLIST.read_text(encoding="utf-8"), q.checklist())
        self.assertEqual(len(q.IDS) * len(q.TARGETS) * len(q.VERSIONS), 1328)
        with self.assertRaises(ValueError):
            json.loads('{"B01": 1, "B01": 2}', object_pairs_hook=q.unique)

    def test_empty_smoke_and_tampered_reports_cannot_qualify(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with redirect_stdout(StringIO()):
                self.assertEqual(q.audit(root), 1)
            doc = q.template("linux-x64", "current")
            doc.update(dict.fromkeys(q.META, "test"))
            doc.update({k: "a" * (64 if k.endswith("sha256") else 40) for k in q.CANDIDATE})
            doc.update(native=True, physical=True)
            index = root / "run.json"
            row = doc["cases"]["G02"]
            row.update(status="pass", expected="cube", observed="cube", owner="test")
            (root / "G02").mkdir()
            for mode in ("direct", "packaged", "comparison"):
                file = root / "G02" / (mode + ".json")
                file.write_text(json.dumps(dict(mode=mode, case="G02", status="pass",
                                                observation="pixels changed")))
                row[mode] = q.sha256(file.read_bytes()).hexdigest()
            index.write_text(json.dumps(doc))
            def results():
                return q.inspect(root, "linux-x64", "current", {})[0]
            self.assertEqual(results(), ["G02"])
            file.write_text("changed")
            self.assertFalse(results())
            index.write_text(json.dumps({"passed": 4, "failed": 0}))
            self.assertFalse(results())
