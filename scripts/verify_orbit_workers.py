"""Check Orbit's P08 worker limits with real Linux CPU affinity masks."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from orbit import check_queue, require
from orbit_build_checks import inspect_native, write_json
from qualify_orbit import unique


def trials(cpus):
    # Include nonzero/sparse CPU numbers. A mask's size determines the limit.
    for jobs in range(1, 9):
        yield cpus, jobs, 42
    for mask in sorted({tuple(cpus), (cpus[-1],), (cpus[0], cpus[-1])}):
        if len(set(mask)) != len(mask):
            continue
        yield mask, None, 0
        yield mask, 8, 4294967295


def check(report, mask, jobs, seed):
    data = json.loads(report.read_bytes(), object_pairs_hook=unique)
    stats = data["parallel"]
    keys = ("logical_cpus", "workers", "peak_tasks", "batches", "elapsed_us")
    require(data["seed"] == seed and data["selection"] == "P08" and data["running"] is False
            and len(data["cases"]) == 1, f"Wrong workload in {report}")
    require(all(type(stats[k]) is int and stats[k] > 0 for k in keys)
            and stats["logical_cpus"] == len(mask) and stats["workers"] == min(len(mask), jobs or 8)
            and stats["peak_tasks"] <= stats["workers"] and stats["batches"] == 32,
            f"Wrong worker limits or incomplete work in {report}")
    row = data["cases"][0]
    require(row["id"] == "P08" and row["status"] == "blocked" and
            row["observed"].startswith(f"32/32 batches, peak {stats['peak_tasks']} concurrent tasks."),
            f"Unexpected workload result in {report}")
    check_queue(stats, row)
    return stats


def run(binary, out):
    import resource

    cpus = sorted(os.sched_getaffinity(0))
    native = inspect_native(binary)
    out.mkdir(parents=True)
    records = []
    for index, (mask, jobs, seed) in enumerate(trials(cpus)):
        report = out / f"load-{index:02}.json"
        command = ["taskset", "--cpu-list", ",".join(map(str, mask)), str(binary),
                   "--suite", "full", "--case", "P08", "--seed", str(seed), "--report", str(report)]
        if jobs is not None:
            command.extend(["--jobs", str(jobs)])
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.monotonic_ns()
        child = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=100)
        wall = time.monotonic_ns() - start
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
        require(child.returncode == 3, f"{command} exited {child.returncode}: {child.stderr!r}")
        stats = check(report, mask, jobs, seed)
        records.append(dict(command=command, report=report.name, cpus=mask, jobs=jobs, seed=seed,
                            wall_ns=wall, cpu_us=round(cpu*1e6), exit=child.returncode, **stats))
    rejected = []
    for bad in (["0"], ["9"], ["-1"], ["2.5"], ["1", "--jobs", "2"]):
        report = out / "invalid.json"
        command = [str(binary), "--suite", "full", "--case", "P08", "--report", str(report), "--jobs", *bad]
        child = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
        require(child.returncode == 2 and not child.stdout and b"Usage:" in child.stderr
                and not report.exists(), f"Unexpected result for {command}")
        rejected.append(dict(command=command, exit=child.returncode, stderr=child.stderr.decode()))
    require(inspect_native(binary) == native, "Executable changed during worker tests")
    write_json(out / "workers.json", dict(binary=native, available=cpus, trials=records, rejected=rejected))
    print(f"{len(records)} worker trials, {len(rejected)} invalid requests rejected on CPUs {cpus}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.binary.resolve(strict=True), args.output.resolve())
