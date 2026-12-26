"""Measure P08 in two trusted local desktop builds. Replay saved reports without executing them."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess as sp
import time

from orbit_build_checks import digest, inspect_native, require, write_json
from qualify_orbit import unique
from verify_orbit_workers import check

ROUNDS = 8
SIDES = ("direct", "packaged")
MODES = ("serial", "auto")


def plan():
    # Keep one warm-up per cell. Balance which build and mode goes first.
    for index in range(ROUNDS + 1):
        for side in (SIDES if index % 2 else SIDES[::-1]):
            for mode in (MODES if index % 4 < 2 else MODES[::-1]):
                yield index, side, mode, f"{index:02}-{side}-{mode}.json"


def windows_cpu_ns(process):
    import ctypes as c
    from ctypes import wintypes as w

    get_times = c.WinDLL("kernel32", use_last_error=True).GetProcessTimes
    get_times.argtypes = [w.HANDLE] + [c.POINTER(w.FILETIME)] * 4
    get_times.restype = w.BOOL
    times = [w.FILETIME() for _ in range(4)]
    # CPython holds this handle until Popen is released, even after wait().
    if not get_times(int(process._handle), *(c.byref(t) for t in times)):
        raise c.WinError(c.get_last_error())
    return sum((t.dwHighDateTime << 32) + t.dwLowDateTime for t in times[2:]) * 100


def measure(command):
    if os.name != "nt":
        import resource
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
    # Older Windows Python builds expose roughly 16 ms ticks via monotonic_ns.
    # This can make a whole process appear shorter than its own timed workload.
    start = time.perf_counter_ns()
    with sp.Popen(command, stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.PIPE) as child:
        try:
            stdout, stderr = child.communicate(timeout=100)
        except sp.TimeoutExpired:
            child.kill()
            child.communicate()
            raise
        wall = time.perf_counter_ns() - start
        require(child.returncode == 3, f"P08 exit {child.returncode}: {stdout!r} {stderr!r}")
        if os.name == "nt":
            cpu = windows_cpu_ns(child)
        else:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu = round((after.ru_utime - before.ru_utime + after.ru_stime - before.ru_stime) * 1e9)
    return dict(command=command, exit=child.returncode, wall_ns=wall, cpu_ns=cpu)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def arguments(mode, report):
    return ["--suite", "full", "--case", "P08", "--seed", "42", "--report", report] + (
        ["--jobs", "1"] if mode == "serial" else [])


def verify(folder, binaries, cpus):
    data = read(folder / "measurements.json")
    require(data["binaries"] == binaries and type(cpus) is int and cpus > 0, "Wrong P08 build or CPU count")
    records = data["trials"]
    require(len(records) == 4 * (ROUNDS + 1), "Incomplete P08 trials")
    samples = {(side, mode): [] for side in SIDES for mode in MODES}
    for row, (index, side, mode, name) in zip(records, plan()):
        command = row["command"]
        require(isinstance(command, list) and len(command) in (9, 11)
                and all(isinstance(arg, str) for arg in command), f"Invalid P08 command for {name}")
        paths = [arg.replace("\\", "/") for arg in command]
        require(paths[0].endswith(f"/{side}/app/{binaries[side]['name']}")
                and paths[8].endswith("/" + name) and command[1:] == arguments(mode, command[8])
                and row["exit"] == 3 and row["report_sha256"] == digest(folder / name), f"Wrong P08 invocation for {name}")
        stats = check(folder / name, range(cpus), 1 if mode == "serial" else None, 42)
        wall, cpu = row["wall_ns"], row["cpu_ns"]
        # Windows may round a short process's CPU time down to zero.
        require(type(wall) is int and wall >= (stats["elapsed_us"] + stats["queue_us"]) * 1000 and type(cpu) is int and cpu >= 0,
                f"Invalid P08 timing for {name}")
        if index:
            samples[side, mode].append((wall, cpu, stats["elapsed_us"], stats["queue_us"]))
    result = {}
    for (side, mode), pairs in samples.items():
        wall, cpu, batches, queue = zip(*pairs)
        result.setdefault(side, {})[mode] = dict(
            samples=len(pairs), median_ms=round(median(wall) / 1e6, 3),
            batches_ms=round(median(batches) / 1000, 3), queue_ms=round(median(queue) / 1000, 3),
            cpu_per_wall=round(sum(cpu) / sum(wall), 3),
            workers=min(cpus, 8) if mode == "auto" else 1)
    return result


def run(root):
    folder = root / "scaling"
    folder.mkdir()
    exe = "orbit.exe" if os.name == "nt" else "orbit"
    apps = {side: root / side / "app" / exe for side in SIDES}
    binaries = {side: inspect_native(path) for side, path in apps.items()}
    cpus = read(root / "direct/catalog.json")["parallel"]["logical_cpus"]
    records = []
    for _, side, mode, name in plan():
        row = measure([str(apps[side]), *arguments(mode, str(folder / name))])
        records.append(dict(row, report_sha256=digest(folder / name)))
    require(all(inspect_native(path) == binaries[side] for side, path in apps.items()), "P08 binary changed")
    clock = time.get_clock_info("perf_counter")
    write_json(folder / "measurements.json", dict(binaries=binaries, trials=records,
               wall_clock=dict(name="perf_counter_ns", implementation=clock.implementation,
                               resolution_seconds=clock.resolution)))
    result = verify(folder, binaries, cpus)
    write_json(folder / "summary.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    run(parser.parse_args().results.resolve(strict=True))
