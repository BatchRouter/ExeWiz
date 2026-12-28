"""Summarize the two eight-language Linux runs without publishing local file paths."""

import argparse
import json
from pathlib import Path
import re

from collect_suite_reports import CATALOG, SUMS, collect


def summarize(headless, desktop, checksums):
    ids = re.findall(r"^\| ([A-Z][0-9]{2}) \|", CATALOG.read_text(encoding="utf-8"), flags=re.M)
    languages = {Path(n).stem.removeprefix("Suite-"): h
                 for h, n in (line.split() for line in checksums.read_text().splitlines())}
    if len(set(ids)) != 83 or len(languages) != 8:
        raise ValueError("Check catalog and sample count")
    result = {"platform": "linux-x64", "package_sha256": languages, "qualified": False}
    for mode, directory in (("headless", headless), ("desktop", desktop)):
        reports = collect(directory, languages, mode, "linux-x64", ids)
        for row in reports:
            name = row["language"]
            raw = json.loads((directory / f"{name}.json").read_bytes())
            case = next(c for c in raw["cases"] if c["id"] == "N12")
            if (case["evidence"] != "Language" or case["status"] != "pass"
                    or case["detail"] != f"{name} read 8 bytes and rejected a 7-byte body"):
                raise ValueError(f"{mode} {name} has no verified HTTP response")
            row["N12"] = case["detail"]
        result[mode] = reports
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headless", type=Path)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("--checksums", type=Path, default=SUMS, help="Suite hashes from the tested revision")
    args = parser.parse_args()
    print(json.dumps(summarize(args.headless, args.desktop, args.checksums), allow_nan=False, separators=(",", ":")))
