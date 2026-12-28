"""Protect historical identities and prevent incorrect release handoffs."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import collection


class CollectionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ewiz = self.root / "ewiz"

    def test_inventory_matches_reviewed_release_snapshot(self):
        pins = collection.catalog()
        self.assertEqual(len(pins), 136)
        self.assertEqual(len({name for name, tag in pins}), 20)
        self.assertEqual(sum(row[0] == "Preview" for row in pins.values()), 25)
        self.assertEqual(sum(row[2] == "Setup" for row in pins.values()), 3)
        self.assertEqual(sum(len(row[3]) for row in pins.values()), 479)
        self.assertEqual(sum(len(row[5]) for row in pins.values()), 598)
        self.assertEqual(pins["DocWiz", "v0.2.1"][3], {"web"})
        self.assertEqual(pins["SearchWiz", "v0.1.0"][3], {"windows-x64", "linux-x64"})

    def test_ledger_requires_unique_matching_release_urls(self):
        path = self.root / "inventory.md"
        line = "| [FooWiz v1.2.3](https://github.com/BatchRouter/FooWiz/releases/tag/v1.2.3) | Stable | No | Missing |\n"
        for text in [line * 2, line.replace("/FooWiz/", "/BarWiz/"),
                     line.replace("Missing", "FooWiz.ewz"), line.replace("v1.2.3", "../../bad")]:
            path.write_text(text)
            with self.assertRaises(ValueError):
                collection.published(path)

    def test_live_audit_rejects_replaced_assets_and_channel_changes(self):
        pin = dict(file="FooWiz.zip", size=5, sha256="a" * 64)
        selected = {("FooWiz", "v1.0.0"): ("Stable", "Yes", "App", {"linux-x64"}, "", {"linux-x64": pin})}
        asset = dict(state="uploaded", name=pin["file"], size=pin["size"], digest="sha256:" + pin["sha256"])
        release = dict(tag_name="v1.0.0", immutable=True, prerelease=False, assets=[asset])
        with patch.object(collection.audit, "published", return_value=[release]) as api:
            collection.check_upstream(selected, complete=False)
            api.assert_called_once_with("BatchRouter/FooWiz")
            for item, key, wrong in [(asset, "state", "pending"), (asset, "size", 4), (asset, "digest", None),
                                     (release, "prerelease", True), (release, "immutable", False)]:
                with self.subTest(field=key), patch.dict(item, {key: wrong}), self.assertRaises(ValueError):
                    collection.check_upstream(selected, complete=False)
            api.return_value = []
            with self.assertRaisesRegex(ValueError, "Missing releases"):
                collection.check_upstream(selected, complete=False)

    def test_check_archive_and_reject_mismatches(self):
        file = self.root / "SearchWiz-v0.1.0-Setup.ewz"
        file.write_bytes(b"fixture")
        sha = hashlib.sha256(b"fixture").hexdigest()
        info = dict(id="com.batchrouter.findwiz", name="FindWiz", digest=sha, mode="install",
                    version="0.1.0", targets=["linux-x64"])
        check = dict(target="linux-x64", files=2, bytes=42, entry="FindWiz")
        result = dict(executed=False, ok=True, report=dict(info=info, results=[check]))
        args = SimpleNamespace(ewiz=self.ewiz, check=True)
        selection = {("SearchWiz", "v0.1.0"): ("Stable", "Yes", "App", {"linux-x64"}, sha, {})}
        rows = [("SearchWiz", "v0.1.0", "Stable", "Yes", "App", "linux-x64", file.name,
                 file.stat().st_size, sha, "https://github.com/BatchRouter/SearchWiz/releases/tag/v0.1.0")]
        for name, data in collection.metadata(rows, []).items():
            (self.root / name).write_bytes(data)
        with patch.object(collection.subprocess, "check_output") as run:
            run.return_value = json.dumps(result)
            collection.assemble(self.root, selection, args)
            run.assert_called_once_with([self.ewiz, "test", file, "--json"], timeout=600)
            for record, key, wrong in [(info, "version", "0.2.0"), (info, "id", "com.batchrouter.searchwiz"),
                                       (info, "mode", "run"), (check, "target", "windows-x64"),
                                       (check, "bytes", 0), (result, "executed", True), (result, "ok", False)]:
                with self.subTest(key=key), patch.dict(record, {key: wrong}):
                    run.return_value = json.dumps(result)
                    with self.assertRaises(ValueError):
                        collection.assemble(self.root, selection, args)
            run.return_value = json.dumps(result)
            unexpected = self.root / "extra.ewz"
            unexpected.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "Unexpected files"):
                collection.assemble(self.root, selection, args)
            unexpected.unlink()
            (self.root / "index.html").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "Unexpected index"):
                collection.assemble(self.root, selection, args)
            file.write_bytes(b"changed")
            run.reset_mock()
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                collection.assemble(self.root, selection, args)
            run.assert_not_called()
