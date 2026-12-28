"""Offline regression tests for historical release packaging."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import check_history
import history


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))

    def test_inventory(self):
        pins = history.load()
        current = json.loads((history.BASE / "releases.json").read_bytes())
        self.assertEqual(len(pins), 117)
        self.assertEqual(len(check_history.references(pins)), 117)
        self.assertEqual(sum(map(len, pins.values())), 532)
        self.assertTrue(set(pins).isdisjoint((n, p["version"]) for n, p in current.items()))
        self.assertEqual(set(pins["ExeWiz", "v0.4.0"]), {"linux-x64", "windows-x64", "checksums"})
        self.assertEqual(set(pins["StartWiz", "v0.1.0"]), {"site", "checksums"})

    def test_references_require_one_digest_per_package(self):
        path = self.base / "digests"
        file = "SearchWiz/v0.1.0/FindWiz-Setup.ewz"
        pins = {("SearchWiz", "v0.1.0"): {}}
        line = "a" * 64 + "  " + file + "\n"
        path.write_text(line)
        self.assertEqual(check_history.references(pins, path), {file: "a" * 64})
        for bad in ("", line + line, line.replace("FindWiz", "SearchWiz"), "x" + line[1:]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path.write_text(bad)
                check_history.references(pins, path)

    def test_bad_rows(self):
        path = self.base / "invalid.tsv"
        rows = history.CATALOG.read_text().splitlines()
        for bad in (rows[:2], rows + [rows[-1]], [rows[0], rows[1] + "z"],
                    [rows[0], rows[1].replace("SHA256SUMS", "../SHA256SUMS")]):
            with self.subTest(row=bad[-1]), self.assertRaises(ValueError):
                path.write_text("\n".join(bad))
                history.load(path)

    def test_publisher_digest_is_independent_of_download_pins(self):
        folder = self.base / "DocWiz/v0.1.0"
        folder.mkdir(parents=True)
        rows = {}
        for role, name, data in [("site", "site.zip", b"content"),
                                 ("checksums", "SHA256SUMS", b"0" * 64 + b"  site.zip\n")]:
            (folder / name).write_bytes(data)
            rows[role] = dict(file=name, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        with self.assertRaisesRegex(ValueError, "Publisher digest mismatch"):
            history.verified("DocWiz", "v0.1.0", rows, self.base, self.base)

    def test_preview_keeps_shell_executable_out_of_the_entry_point(self):
        archive = self.base / "release.zip"
        with zipfile.ZipFile(archive, "w") as f:
            f.writestr("ShellWiz.exe", b"original")
        root = self.base / "stage"
        with patch.object(history, "helper") as helper:
            entry = history.native("ShellWiz", "v0.1.0", "windows-x64", archive,
                                   root, self.base, None)
        self.assertEqual(entry, "wiz-preview.exe")
        helper.assert_called_once_with(self.base, "windows-x64", root, entry)
        self.assertEqual((root / "ShellWiz.exe").read_bytes(), b"original")

    def test_archived_cli_has_a_separate_desktop_entry(self):
        archive = self.base / "release.zip"
        with zipfile.ZipFile(archive, "w") as f:
            f.writestr("grepwiz.exe", b"original")
        root = self.base / "stage"
        with patch.object(history, "helper"):
            entry = history.native("GrepWiz", "v0.1.0", "windows-x64", archive,
                                   root, self.base, None)
        self.assertEqual(entry, "wiz-terminal.exe")
        self.assertEqual((root / "ewz-cli.exe").read_bytes(), b"original")

    def test_local_links_keep_fragments_and_external_links(self):
        archive = self.base / "site.zip"
        with zipfile.ZipFile(archive, "w") as f:
            f.writestr("site/index.html", '<a href="../a/#s">A</a><a href="https://example.org/">B</a>')
        entry = history.web("DocWiz", "v0.1.0", {"site": archive}, self.base / "web")
        self.assertEqual((self.base / "web" / entry).read_text(),
                         '<a href="../a/index.html#s">A</a><a href="https://example.org/">B</a>')

    def test_archived_portal_home_opens_the_page(self):
        archive = self.base / "site.zip"
        with zipfile.ZipFile(archive, "w") as f:
            f.writestr("index.html", '<a href="./">StartWiz</a>')
        entry = history.web("StartWiz", "v0.1.0", {"site": archive}, self.base / "web")
        self.assertEqual((self.base / "web" / entry).read_text(), '<a href="./index.html">StartWiz</a>')

    def test_preserve_existing_output(self):
        dest = self.base / "CoreWiz/v0.1.0"
        dest.mkdir(parents=True)
        for name in ("SHA256SUMS", "CoreWiz-Setup.ewz"):
            with self.subTest(name=name):
                (dest / name).write_text("existing")
                with self.assertRaises(FileExistsError):
                    history.build("CoreWiz", "v0.1.0", {}, None, self.base, None, None)
                self.assertEqual((dest / name).read_text(), "existing")
                (dest / name).unlink()
