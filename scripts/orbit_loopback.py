"""Repeat N01 and N05 on trusted native builds and retain every failed exchange."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import time

from orbit_build_checks import inspect_native, require, write_json
from orbit_scaling import read


def validate(data, case, seed, code):
    peer = {"N01": "127.0.0.1", "N05": "::1"}[case]
    expected = peer + " peer verified, five binary bytes, ordered OK and echo, incomplete frame rejected, reverse reply after EOF"
    require(data["schema"] == 1 and data["language"] == "C++" and data["running"] is False
            and data["seed"] == seed and data["selection"] == case and len(data["cases"]) == 1,
            "Unexpected loopback session")
    row = data["cases"][0]
    require(code == 0 and row["id"] == case and row["status"] == "pass" and row["observed"] == expected,
            f"Loopback check failed for {case} at seed {seed}: {row}")


def run(root):
    folder = root / "loopback"
    folder.mkdir()
    apps = {}
    for side in ("direct", "packaged"):
        manifest = read(root / side / "native.json")
        binary = root / side / "app" / ("orbit.exe" if manifest["target"].startswith("windows-") else "orbit")
        require(inspect_native(binary) == manifest, f"Changed {side} binary")
        apps[side] = binary

    def exchange(spec):
        side, case, seed = spec
        report = folder / f"{side}-{case}-{seed}.json"
        command = [str(apps[side]), "--suite", "full", "--case", case, "--seed", str(seed),
                   "--report", str(report)]
        start = time.monotonic_ns()
        child = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        return dict(side=side, case=case, seed=seed, report=report.name, command=command,
                    exit=child.returncode, elapsed_ns=time.monotonic_ns()-start,
                    stderr=child.stderr.decode(errors="replace"))

    plan = [(side, case, seed) for seed in (42, 0, 1, 255, 256, 65535, 16711808, 4294967295)
            for case in ("N01", "N05") for side in apps]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(exchange, plan))
    write_json(folder / "exchanges.json", results)
    for result in results:
        validate(read(folder / result["report"]), result["case"], result["seed"], result["exit"])
    print(f"{len(results)} IPv4 and IPv6 exchanges passed across two native applications")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path)
    run(parser.parse_args().builds.resolve(strict=True))
