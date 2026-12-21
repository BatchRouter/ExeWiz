"""Audit downloaded Orbit CI artifacts without running any downloaded code.

Use a checkout at the reviewed revision. Download its five non-Apple artifacts
with gh run download RUN_ID --dir DIR, then run this script with DIR OUTPUT.
OUTPUT must be new. A successful comparison still needs release review.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

from orbit import ROOT, check_apk, check_catalog, check_trial, fingerprint, require
from orbit_build_checks import digest, native_target, verify_archive
from qualify_orbit import IDS, pinned, unique

HOSTS = ("linux-x64", "linux-arm64", "windows-x64", "windows-arm64", "android")


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def inspect_side(folder, host, sources):
    require(read(folder / "sources.json") == sources, "Wrong source inventory")
    report = read(folder / "report.json")
    require(report["status"] == "PASS", "Smoke checks did not pass")
    check_trial(report)
    environment = read(folder / "environment.json")
    if host == "android":
        require(environment["device_type"] == "virtual" and environment["target"] == "android",
                "Expected Android emulator evidence")
        file = folder / "OrbitLab-debug.apk"
        check_apk(file)
        with ZipFile(file) as package:
            for abi in ("arm64-v8a", "x86_64"):
                require(package.namelist().count(f"lib/{abi}/liborbit.so") == 1,
                        f"Expected one Orbit library for {abi}")
    else:
        cpu = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64", "arm64": "arm64"}
        machine = cpu.get(environment["machine"].lower(), "unknown")
        require(environment["system"].lower() + "-" + machine == host
                and environment["target"] == "desktop", "Unexpected desktop host")
        file = folder / "app" / ("orbit.exe" if host.startswith("windows") else "orbit")
        require(native_target(file.read_bytes()) == host, "Incorrect machine code")
        require(read(folder / "native.json") == dict(name=file.name, sha256=digest(file), target=host),
                "Recorded native executable identity changed")
        require("intervalsMs" in report, "Desktop trial is missing frame intervals")
    statuses = check_catalog(folder / "catalog.json")
    return dict(binary_sha256=digest(file), environment=environment, frames=int(report["frames"]),
                fps=float(report["fps"]), p95_ms=float(report["p95Ms"]),
                renderer=report.get("renderer"), cases=statuses)


def compare(folder, host, sources, pin):
    verify_archive(folder / "Orbit-cpp.ewz", sources, pin)
    sides = {side: inspect_side(folder / side, host, sources) for side in ("direct", "packaged")}
    normal, rebuilt = [side["cases"] for side in sides.values()]
    require(normal == rebuilt, f"{host} mismatches {[i for i in IDS if normal[i] != rebuilt[i]]}")
    return sides


def summarize(results, pin):
    lines = ["# Orbit Lab desktop and emulator comparison", "", f"Source EWZ `{pin}`", "",
             "All counts refer to the in-app catalog. Each row has matching ordinary and EWZ outcomes.",
             "External controls and release decisions are separate. Apple hardware and an Android phone remain open.",
             "", "| Host | Pass | Blocked | Pending | Fail | Cancelled |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for host, sides in results.items():
        counts = Counter(sides["direct"]["cases"].values())
        label = "Android emulator" if host == "android" else host
        values = [str(counts[k]) for k in ("pass", "blocked", "pending", "fail", "cancelled")]
        lines.append("| " + " | ".join([label, *values]) + " |")
    lines += ["", "## Case outcomes", "", "| Case | " + " | ".join(results) + " |",
              "| --- |" + " --- |" * len(results)]
    for case in IDS:
        states = [sides["direct"]["cases"][case] for sides in results.values()]
        lines.append("| " + " | ".join([case, *states]) + " |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sources = fingerprint(ROOT / "tests/orbit")
    pin = pinned()
    results = {host: compare(args.artifacts / ("orbit-" + host), host, sources, pin) for host in HOSTS}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "hosts.json").write_text(json.dumps(dict(package_sha256=pin, hosts=results), indent=2) + "\n")
    (args.output / "hosts.md").write_text(summarize(results, pin), encoding="utf-8")
    print(args.output / "hosts.md")


if __name__ == "__main__":
    main()
