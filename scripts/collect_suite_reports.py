"""Publish allowlisted suite results without machine paths or arbitrary diagnostics."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re

BASE = Path(__file__).resolve().parents[1]
SUMS = BASE / "sdk/conformance/SUITE-SHA256SUMS"
CATALOG = BASE / "research/reports/EWZ platform qualification.md"
GRAPHICS = ("fps", "frames", "seconds", "median_ms", "p95_ms", "over_33_ms", "version",
            "renderer", "panel_points", "pixels_per_point", "frame_intervals_ms", "sample_fingerprints")


def collect(directory, languages, mode, host, ids):
    files = sorted(directory.glob("*.json"))
    if {p.stem for p in files} != set(languages):
        raise ValueError(f"{host} {mode} must cover {sorted(languages)}")
    rows = []
    for path in files:
        raw = path.read_bytes()
        r = json.loads(raw)
        expected = {"js": "Node compatibility", "python": "Python compatibility",
                    "java": "native, GraalVM"}.get(path.stem, "native")
        if (r["schema"] != "ewz-qualification-1" or r["platform"] != host
                or r["language"] != path.stem or r["package_sha256"] != languages[path.stem]
                or r["execution"] != expected or r["qualified"] is not False
                or [c["id"] for c in r["cases"]] != ids):
            raise ValueError(f"Unexpected identity, claims or catalog for {path}")
        groups = collections.defaultdict(list)
        durations = {}
        for case in r["cases"]:
            if case["status"] not in {"pass", "fail", "device", "permission", "planned", "untested", "runtime"}:
                raise ValueError(f"Unknown status in {path}")
            groups[case["status"]].append(case["id"])
            if case["ms"] is not None:
                durations[case["id"]] = round(case["ms"], 4)
        item = {"language": path.stem, "execution": r["execution"],
                "setup_ms": round(r["build_ms"], 3), "outcomes": groups, "case_ms": durations,
                "original_report_sha256": hashlib.sha256(raw).hexdigest()}
        if (mode == "headless") != (r["graphics"] is None):
            raise ValueError(f"Wrong mode for {path}")
        if r["graphics"]:
            item["graphics"] = {key: r["graphics"][key] for key in GRAPHICS}
        rows.append(item)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Contains headless/HOST and desktop/HOST folders")
    parser.add_argument("--commit", required=True, help="Full tested ExeWiz commit")
    parser.add_argument("--headless-run", required=True, type=int)
    parser.add_argument("--desktop-run", type=int,
                        help="Separate legacy CoreWiz window run. Otherwise use the six-host ExeWiz run.")
    parser.add_argument("--local-linux", type=Path, help="Additional Linux x64 reports")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.commit):
        parser.error("Provide the full 40-character commit")
    ids = re.findall(r"^\| ([A-Z][0-9]{2}) \|", CATALOG.read_text(encoding="utf-8"), flags=re.M)
    languages = {Path(n).stem.removeprefix("Suite-"): h
                 for h, n in (line.split() for line in SUMS.read_text().splitlines())}
    if not ids or len(ids) != len(set(ids)) or len(languages) != 8:
        raise ValueError("Check the catalog and package digests")
    hosts = ["linux-x64", "windows-x64", "macos-arm64"]
    all_hosts = hosts + ["linux-arm64", "windows-arm64", "macos-x64"]
    run = f"https://github.com/BatchRouter/ExeWiz/actions/runs/{args.headless_run}"
    desktop_run = f"https://github.com/BatchRouter/CoreWiz/actions/runs/{args.desktop_run}" if args.desktop_run else run
    output = {"revision": args.commit, "package_sha256": languages,
              "headless_run": run, "desktop_run": desktop_run,
              "qualified": False, "headless": {}, "desktop": {}}
    for mode in ("headless", "desktop"):
        targets = hosts if mode == "desktop" and args.desktop_run else all_hosts
        for host in targets:
            selection = languages.copy()
            if host in ("windows-arm64", "macos-x64"):
                del selection["java"]
            output[mode][host] = collect(args.directory / mode / host, selection, mode, host, ids)
    if args.local_linux:
        output["local"] = {"linux-x64": collect(args.local_linux, languages, "desktop", "linux-x64", ids)}
    print(json.dumps(output, ensure_ascii=False, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
