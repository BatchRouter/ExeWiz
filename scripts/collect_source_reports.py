"""Validate all six independent compiler comparisons and retain the original digests."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from check_source import CSHARP, INVALID, PINS, SUM, VALID

TARGETS = {
    "ubuntu-24.04": ("Linux", "amd64"),
    "ubuntu-24.04-arm": ("Linux", "arm64"),
    "windows-latest": ("Windows", "amd64"),
    "windows-11-arm": ("Windows", "arm64"),
    "macos-26-intel": ("Darwin", "amd64"),
    "macos-26": ("Darwin", "arm64"),
}


def collect(directory, *, include_csharp=False):
    reference = json.loads((SUM / "linux-x64.json").read_bytes())["results"]
    pins = PINS
    if include_csharp:
        reference.update(json.loads((SUM / "csharp-linux-x64.json").read_bytes())["results"])
        pins = PINS | CSHARP
    hosts = {}
    for runner, (system, arch) in TARGETS.items():
        path = directory / f"independent-{runner}" / "independent.json"
        raw = path.read_bytes()
        report = json.loads(raw)
        host = f"{system.lower()}/{arch}"
        if (report["target"] != host or report["os"] != system
                or report["results"].keys() != pins.keys()):
            raise ValueError(f"{runner} has the wrong host or language coverage")
        results = {}
        for language, pin in pins.items():
            row = report["results"][language]
            expected = {"package_sha256": pin, "package_bytes": reference[language]["package_bytes"],
                        "vectors_per_binary": len(VALID) + len(INVALID) + 3,
                        "foreground_checks": 3, "diagnostic": True}
            if any(type(row[k]) is not type(v) or row[k] != v for k, v in expected.items()):
                raise ValueError(f"{runner} {language} has an unexpected package or test count")
            if type(row["executable_bytes"]) is not int or row["executable_bytes"] <= 0:
                raise ValueError(f"Invalid image size for {runner} {language}")
            for key in ("direct_sha256", "executable_sha256"):
                if not re.fullmatch("[0-9a-f]{64}", row[key]):
                    raise ValueError(f"Invalid {key} for {runner} {language}")
            results[language] = dict(expected, executable_bytes=row["executable_bytes"],
                                     executable_sha256=row["executable_sha256"],
                                     direct_sha256=row["direct_sha256"])
            # Older archives predate byte-level classification.
            if "image_comparison" in row:
                kind = row["image_comparison"]
                same = row["direct_sha256"] == row["executable_sha256"]
                allowed = ["identical"] if same else ["other-difference"]
                if not same and system == "Windows":
                    allowed.append("coff-timestamp-only")
                if kind not in allowed:
                    raise ValueError(f"Inconsistent byte comparison for {runner} {language}")
                results[language]["image_comparison"] = kind
        hosts[host] = {"report_sha256": hashlib.sha256(raw).hexdigest(), "results": results}
    return hosts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Contains independent-RUNNER artifact folders")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run", required=True, type=int)
    parser.add_argument("--include-csharp", action="store_true",
                        help="Require all five languages. Older runs cover the original four.")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.commit) or args.run < 1:
        parser.error("Provide a full commit and a positive workflow run ID")
    print(json.dumps({"revision": args.commit,
                      "run": f"https://github.com/BatchRouter/ExeWiz/actions/runs/{args.run}",
                      "hosts": collect(args.directory, include_csharp=args.include_csharp)}, indent=2))
