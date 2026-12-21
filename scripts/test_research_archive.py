"""Keep the complete research archive, SDK and lab in the offline handbook."""
from base64 import b64decode
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from build_manual import EXAMPLES, PAGES, ROOT, build
from export_research import checked_samples


class Downloads(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "a" and "download" in attributes:
            data = attributes["href"].removeprefix("data:application/octet-stream;base64,")
            self.files.append((attributes["download"], b64decode(data, validate=True)))


class ResearchArchive(unittest.TestCase):
    def test_export_rejects_missing_unexpected_and_changed_samples(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            samples = {f"Suite-{i}.ewz": bytes([i]) for i in range(8)}
            pins = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                           for name, data in samples.items())
            for name, data in samples.items():
                (root / name).write_bytes(data)
            self.assertEqual(dict(checked_samples(root, pins)), samples)
            extra = root / "extra.ewz"
            extra.touch()
            with self.assertRaisesRegex(ValueError, "inventory"):
                list(checked_samples(root, pins))
            extra.unlink()
            path = root / "Suite-0.ewz"
            path.unlink()
            with self.assertRaisesRegex(ValueError, "inventory"):
                list(checked_samples(root, pins))
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                list(checked_samples(root, pins))

    def test_research_sdk_and_lab_have_manual_destinations(self):
        names = subprocess.check_output(
            ["git", "ls-files", "-z", "--", "research", "sdk", "src/lab.rs", "src/lab"], cwd=ROOT
        ).decode("utf-8").split("\0")
        tracked = set(filter(None, names))
        self.assertIn("research/README.md", tracked)
        self.assertEqual(tracked - PAGES.keys() - EXAMPLES.keys(), set())

    def test_embedded_downloads_match_the_checkout(self):
        with TemporaryDirectory() as directory:
            handbook = Path(directory) / "handbook.html"
            build(handbook)
            parser = Downloads()
            parser.feed(handbook.read_text(encoding="utf-8"))
            parser.close()
        self.assertEqual(len(parser.files), len(EXAMPLES))
        for source, (name, data) in zip(EXAMPLES, parser.files):
            with self.subTest(source=source):
                path = ROOT / source
                self.assertEqual(name, path.name)
                self.assertEqual(data, path.read_text(encoding="utf-8").encode("utf-8"))
