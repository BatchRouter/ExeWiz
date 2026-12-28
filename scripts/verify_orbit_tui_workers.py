"""Run independent Linux terminal sessions under CPU affinity limits, or replay their reports."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import time

from orbit import check_queue
from orbit_build_checks import digest, require, write_json
from orbit_controls import read_report
from orbit_tui import exercise, verify
from verify_orbit_topology import masks, topology


def comparable(report, cpus):
    stats = report["parallel"]
    keys = ("logical_cpus", "workers", "peak_tasks", "batches", "elapsed_us")
    require(all(type(stats[k]) is int and stats[k] > 0 for k in keys)
            and stats["logical_cpus"] == cpus and stats["workers"] == min(cpus, 8)
            and stats["peak_tasks"] <= stats["workers"] and stats["batches"] == 32,
            "TUI ignored the worker limit or lost work")
    rows = {r["id"]: dict(r) for r in report["cases"]}
    # Only elapsed durations and the peak vary. Check them before comparing everything else.
    timer = rows["P03"]
    match = re.fullmatch(r"([0-9]+) us", timer["observed"])
    require(timer["status"] == "pass" and match and int(match[1]) >= 20000, "Early steady clock wakeup")
    timer["observed"] = "valid duration"
    idle = rows["N04"]
    match = re.fullmatch(r"Idle read timed out after ([0-9]+) ms, next byte matched", idle["observed"])
    require(idle["status"] == "pass" and match and 50 <= int(match[1]) < 2000, "Invalid idle read recovery")
    idle["observed"] = "valid timeout and recovery"
    load = rows["P08"]
    check_queue(stats, load)
    prefix = f"32/32 batches, peak {stats['peak_tasks']} concurrent tasks. "
    require(load["status"] == "blocked" and load["observed"].startswith(prefix), "Wrong CPU batch result")
    load["observed"] = load["observed"][len(prefix):]
    return rows


def command(path, mask):
    return ["taskset", "--cpu-list", ",".join(map(str, mask)), str(path)]


def replay(folder, apps):
    meta = read_report(folder / "sessions.json")
    groups = masks(meta["cores"])
    plan = [(side, label) for label in groups for side in apps]
    trials = meta["trials"]
    sources = meta["paths"]
    require(set(sources) == set(apps) and len(set(sources.values())) == len(apps)
            and all(Path(name).is_absolute() for name in sources.values())
            and len(trials) == len(plan) and meta["binaries"] == {s: digest(p) for s, p in apps.items()},
            "Wrong executable or session count")
    reference = None
    for (side, label), item in zip(plan, trials):
        path = folder / f"{side}-{label}" / "tui.json"
        mask = groups[label]
        cmd = item["command"]
        require(item["side"] == side and item["mask"] == label and cmd == command(sources[side], mask)
                and digest(path) == item["sha256"]
                and type(item["start"]) is int and type(item["end"]) is int and 0 < item["start"] < item["end"],
                f"Incorrect launch evidence for {side} on {label}")
        data = read_report(path)
        verify(data, False)
        result = comparable(data["export"], len(mask))
        if reference is None:
            reference = result
        require(reference == result, f"Different case output for {side} on {label}")
    peak = max(sum(t["start"] <= r["start"] < t["end"] for t in trials) for r in trials)
    require(2 <= peak <= 4, "Expected overlapping terminal trials")
    return dict(sessions=len(trials), peak_sessions=peak, masks=groups, cases=len(reference))


def run(folder, apps):
    require(len(set(apps.values())) == len(apps), "Use two independent build paths")
    cores = topology()
    groups = masks(cores)
    binaries = {s: digest(p) for s, p in apps.items()}
    folder.mkdir(parents=True)

    def trial(pair):
        side, label = pair
        cwd = folder / f"{side}-{label}"
        cwd.mkdir()
        cmd = command(apps[side], groups[label])
        start = time.monotonic_ns()
        data = exercise(cmd, cwd)
        end = time.monotonic_ns()
        path = cwd / "tui.json"
        write_json(path, data)
        return dict(side=side, mask=label, command=cmd, start=start, end=end, sha256=digest(path))

    with ThreadPoolExecutor(max_workers=4) as pool:
        trials = list(pool.map(trial, [(s, k) for k in groups for s in apps]))
    require(topology() == cores, "CPU affinity changed during test")
    write_json(folder / "sessions.json", dict(cores=cores, binaries=binaries, trials=trials,
                                              paths={s: str(p) for s, p in apps.items()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path)
    parser.add_argument("packaged", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true", help="Only read existing evidence")
    args = parser.parse_args()
    binaries = {side: getattr(args, side).resolve(strict=True) for side in ("direct", "packaged")}
    if not args.verify:
        run(args.output.resolve(), binaries)
    print(replay(args.output.resolve(), binaries))
