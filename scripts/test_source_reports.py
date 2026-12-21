"""Protect the distinction between equivalent behavior and identical output bytes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_source import image_comparison
from collect_source_reports import collect, SUM, TARGETS


class IndependentComparisons(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for runner, (system, arch) in TARGETS.items():
            report = json.loads((SUM / "linux-x64.json").read_bytes())
            report.update(os=system, target=f"{system.lower()}/{arch}")
            path = self.root / f"independent-{runner}" / "independent.json"
            path.parent.mkdir()
            path.write_text(json.dumps(report))
        self.path = self.root / "independent-windows-11-arm" / "independent.json"
        self.report = json.loads(self.path.read_bytes())

    def test_five_language_run_requires_csharp_on_every_host(self):
        with self.assertRaises(ValueError):
            collect(self.root, include_csharp=True)
        extra = json.loads((SUM / "csharp-linux-x64.json").read_bytes())["results"]
        for path in self.root.glob("independent-*/independent.json"):
            report = json.loads(path.read_bytes())
            report["results"].update(extra)
            path.write_text(json.dumps(report))
        self.assertEqual(len(collect(self.root, include_csharp=True)), 6)
        with self.assertRaises(ValueError):
            collect(self.root)
        self.path.write_text(json.dumps(self.report))
        with self.assertRaises(ValueError):
            collect(self.root, include_csharp=True)

    def test_hash_difference_is_preserved_and_local_metadata_is_omitted(self):
        row = self.report["results"]["rs"]
        row.update(direct_sha256="b" * 64, private_path="local-only")
        self.path.write_text(json.dumps(self.report))
        reports = collect(self.root)
        self.assertEqual(len(reports), 6)
        result = reports["windows/arm64"]["results"]["rs"]
        self.assertEqual(result["direct_sha256"], "b" * 64)
        self.assertNotEqual(result["direct_sha256"], result["executable_sha256"])
        self.assertNotIn("private_path", result)

    def test_only_the_four_coff_timestamp_bytes_can_vary(self):
        image = b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0" + bytes(28)
        self.assertEqual(image_comparison(image, image), "identical")
        changed = image[:72] + bytes([1, 2, 3, 4]) + image[76:]
        self.assertEqual(image_comparison(image, changed), "coff-timestamp-only")
        for index in (0, 60, 64, 71, 76, len(image) - 1):
            other = bytearray(changed)
            other[index] ^= 1
            self.assertEqual(image_comparison(image, other), "other-difference")
        self.assertEqual(image_comparison(image, changed[:-1]), "other-difference")
        self.assertEqual(image_comparison(image[:76], changed[:76]), "other-difference")

    def test_timestamp_only_requires_windows_and_different_digests(self):
        row = self.report["results"]["c"]
        row["image_comparison"] = "coff-timestamp-only"
        self.path.write_text(json.dumps(self.report))
        with self.assertRaises(ValueError):
            collect(self.root)
        row["direct_sha256"] = "a" * 64
        self.path.write_text(json.dumps(self.report))
        result = collect(self.root)["windows/arm64"]["results"]["c"]
        self.assertEqual(result["image_comparison"], "coff-timestamp-only")
        other = self.root / "independent-ubuntu-24.04" / "independent.json"
        other.write_text(json.dumps(self.report | {"os": "Linux", "target": "linux/amd64"}))
        with self.assertRaises(ValueError):
            collect(self.root)

    def test_incomplete_or_mislabeled_run_is_rejected(self):
        self.path.unlink()
        with self.assertRaises(FileNotFoundError):
            collect(self.root)
        for change in ({"target": "windows/amd64"}, {"os": "Linux"}, {"results": {}}):
            self.path.write_text(json.dumps(self.report | change))
            with self.assertRaises(ValueError):
                collect(self.root)

    def test_unexpected_package_or_evidence_is_rejected(self):
        original = self.report["results"]["go"]
        for key, value in (("diagnostic", 1), ("vectors_per_binary", 0), ("foreground_checks", 2),
                           ("package_sha256", "a" * 64), ("package_bytes", -1),
                           ("direct_sha256", "invalid"), ("executable_bytes", 0)):
            with self.subTest(key=key):
                self.report["results"]["go"] = original | {key: value}
                self.path.write_text(json.dumps(self.report))
                with self.assertRaises(ValueError):
                    collect(self.root)


class ArchiveDownload(unittest.TestCase):
    def test_only_exact_verified_archives_are_written(self):
        import hashlib
        import io
        import zipfile
        from fetch_native_reports import unpack

        def zipped(name):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w") as archive:
                archive.writestr(name, b"{}")
            data = stream.getvalue()
            return data, "sha256:" + hashlib.sha256(data).hexdigest()

        expected = {"independent.json"}
        data, digest = zipped("independent.json")
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "reports"
            for raw, sha in ((data + b"x", digest), zipped("../independent.json"), zipped("c.json")):
                with self.assertRaises(ValueError):
                    unpack(raw, sha, directory, expected)
                self.assertFalse(directory.exists())
            unpack(data, digest, directory, expected)
            self.assertEqual((directory / "independent.json").read_bytes(), b"{}")

    def test_run_must_match_revision_workflow_and_conclusion(self):
        from unittest.mock import patch
        from fetch_native_reports import fetch

        meta = {"head_sha": "a" * 40, "conclusion": "success",
                "path": ".github/workflows/native-source.yml"}
        for change in ({"head_sha": "b" * 40}, {"conclusion": "failure"}, {"path": "other.yml"}):
            with patch("fetch_native_reports.gh", return_value=json.dumps(meta | change)) as request:
                with self.assertRaises(ValueError):
                    fetch(1, meta["head_sha"], Path("unused"))
                request.assert_called_once_with("runs/1")
