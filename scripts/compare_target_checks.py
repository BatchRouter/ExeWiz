"""Measure two Linux release builds of ewiz test on the same pinned EWZ files."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import tempfile
import time

MATRIX = Path(__file__).resolve().parents[1] / "research/results/installer-matrix.tsv"
CASES = {("FileWiz", "v0.1.0"), ("BenchWiz", "v0.1.0"), ("StartWiz", "v0.2.0")}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def cpu_ns():
    stats = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((stats.ru_utime + stats.ru_stime) * 1e9)


def measure(tools, package, targets, work):
    output = None
    samples = []
    for i in range(7):
        order = list(tools) if i % 2 == 0 else list(reversed(tools))
        for name in order:
            cpu = cpu_ns()
            start = time.monotonic_ns()
            result = subprocess.run([tools[name], "test", package, "--json"], cwd=work,
                                    check=True, capture_output=True, timeout=300)
            elapsed = time.monotonic_ns() - start
            used = cpu_ns() - cpu
            if output is None:
                output = result.stdout
                data = json.loads(output)
                if (data["ok"] is not True or data["executed"] is not False
                        or [r["target"] for r in data["report"]["results"]] != targets):
                    raise ValueError(f"Incorrect baseline for {package.name}")
            if output != result.stdout or result.stderr:
                raise ValueError(f"Different command output for {package.name}")
            if i:
                samples.append({"round": i, "binary": name, "wall_ns": elapsed, "cpu_ns": used})
    return {"stdout_sha256": hashlib.sha256(output).hexdigest(), "samples": samples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "history"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    tools = {"before": args.before.resolve(strict=True), "after": args.after.resolve(strict=True)}
    results = {"system": platform.system(), "machine": platform.machine(), "warmups_per_binary": 1,
               "binary_sha256": {name: digest(path) for name, path in tools.items()}, "cases": []}
    with tempfile.TemporaryDirectory() as work, MATRIX.open(encoding="utf-8") as records:
        for row in csv.DictReader(records, delimiter="\t"):
            key = row["repository"], row["release"]
            if key not in CASES:
                continue
            package = (args.history / key[0] / key[1] / row["file"]).resolve(strict=True)
            if digest(package) != row["sha256"]:
                raise ValueError(f"Unexpected digest for {key}")
            targets = row["extracted_targets"].split(",")
            result = measure(tools, package, targets, work)
            results["cases"].append({"repository": key[0], "release": key[1], "targets": targets,
                                     "sha256": row["sha256"], **result})
    if len(results["cases"]) != len(CASES):
        raise ValueError("Incomplete matrix")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
