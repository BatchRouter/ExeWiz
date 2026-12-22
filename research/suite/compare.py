"""Small Linux CLI comparison. Only generated files inside a new tempdir are used."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile
import time

CASES = {
    "SHA-256": [["hwz", "-a", "sha256", "hash", "input.txt"], ["sha256sum", "input.txt"]],
    "literal search": [["gwz", "-F", "needle", "input.txt"],
                       ["rg", "--no-config", "--color=never", "-F", "-n", "-H", "needle", "input.txt"]],
    "copy": [["cwz", "copy", "--no-clone", "--no-times", "input.txt", "output.txt"],
             ["cp", "--reflink=never", "input.txt", "output.txt"]],
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fixture(path):
    matches = []
    with path.open("xb") as file:
        for i in range(2**19):
            word = "needle" if i % 4096 == 0 else "thread"
            line = f"{i:08d} {word} ".ljust(127, "x") + "\n"
            file.write(line.encode("ascii"))
            if word == "needle":
                matches.append(f"input.txt:{i+1}:{line}")
    return "".join(matches).encode("ascii")


def compare(work, count=30):
    source, dest = work / "input.txt", work / "output.txt"
    matches = fixture(source)
    sha = digest(source)
    result = {"utc": datetime.now(timezone.utc).isoformat(), "kernel": platform.release(),
              "arch": platform.machine(), "bytes": source.stat().st_size, "sha256": sha,
              "governor": Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").read_text().strip(),
              "samples": count, "alternating_order": True, "cases": {}}
    for name, commands in CASES.items():
        reports = []
        for cmd in commands:
            version = subprocess.check_output([cmd[0], "--version"], text=True).splitlines()[0]
            reports.append({"command": cmd, "version": version, "elapsed_ms": [], "rss_kib": []})
        for i in range(-2, count):
            for index in ([0, 1] if i % 2 == 0 else [1, 0]):
                item = reports[index]
                start = time.perf_counter_ns()
                proc = subprocess.run(["/usr/bin/time", "-o", "memory", "-f", "%M", *item["command"]],
                                      cwd=work, capture_output=True, timeout=30, check=True,
                                      env=dict(os.environ, LC_ALL="C", NO_COLOR="1"))
                elapsed = (time.perf_counter_ns() - start) / 1e6
                if name == "copy":
                    if digest(dest) != sha:
                        raise ValueError("Copied bytes changed")
                    dest.unlink()
                elif proc.stdout != (matches if name == "literal search" else f"{sha}  input.txt\n".encode()):
                    raise ValueError(f"{name} returned a different answer")
                if i >= 0:
                    item["elapsed_ms"].append(round(elapsed, 4))
                    item["rss_kib"].append(int((work / "memory").read_text()))
        for item in reports:
            times = item["elapsed_ms"]
            item["median_ms"] = round(statistics.median(times), 3)
            item["p95_ms"] = sorted(times)[math.ceil(.95 * count) - 1]
            item["peak_kib"] = max(item["rss_kib"])
        result["cases"][name] = reports
    if digest(source) != sha:
        raise ValueError("The test input changed")
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="wiz-compare-") as directory:
        print(json.dumps(compare(Path(directory)), indent=2))
