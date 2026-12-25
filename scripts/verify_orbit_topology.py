"""Compare P08 on Linux CPU masks using two trusted native application builds."""
import argparse
import os
from pathlib import Path
from statistics import median

from orbit_build_checks import digest, inspect_native, require, write_json
from orbit_scaling import SIDES, arguments, measure, read
from verify_orbit_workers import check


def topology():
    cores = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        folder = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        cores[str(cpu)] = [int((folder / key).read_text()) for key in ("physical_package_id", "core_id")]
    return cores


def masks(cores):
    cpus = sorted(map(int, cores))
    require(cpus and all(cpu >= 0 and len(cores[str(cpu)]) == 2 and
                         all(type(i) is int and i >= 0 for i in cores[str(cpu)]) for cpu in cpus),
            "Missing physical CPU topology")
    pairs = {}
    for cpu in cpus:
        pairs.setdefault(tuple(cores[str(cpu)]), []).append(cpu)
    primary = next((group for group in pairs.values() if len(group) > 1), [cpus[0]])
    first = primary[0]
    result = {"single": [first]}
    if len(primary) > 1:
        result["siblings"] = primary[:2]
    # Keep both cores on the same socket when the OS exposes a suitable pair.
    others = [group[0] for group in pairs.values() if group[0] != first]
    if others:
        second = next((cpu for cpu in others if cores[str(cpu)][0] == cores[str(first)][0]), others[0])
        result["separate"] = [first, second]
    result["all"] = cpus
    return result


def trials(groups):
    labels = list(groups)
    for index in range(13):
        offset = index % len(labels)
        for label in labels[offset:] + labels[:offset]:
            for side in (SIDES if index % 2 else SIDES[::-1]):
                yield index, label, side, f"{index:02}-{label}-{side}.json"


def command(mask, binary, report):
    return ["taskset", "--cpu-list", ",".join(map(str, mask)), str(binary), *arguments("auto", str(report))]


def verify(folder, binaries):
    data = read(folder / "trials.json")
    groups = masks(data["cores"])
    plan = list(trials(groups))
    require(groups == data["masks"] and len(data["trials"]) == len(plan), "Wrong CPU masks or trial count")
    result = {side: {} for side in SIDES}
    for (index, label, side, name), record in zip(plan, data["trials"]):
        report = folder / name
        cmd = record["command"]
        require(record["index"] == index and record["label"] == label and record["side"] == side
                and record["report"] == name and record["sha256"] == digest(report)
                and record["executable"] == binaries[side] and record["exit"] == 3,
                f"Wrong build, trial or report for {name}")
        require(len(cmd) == 12 and cmd[3].endswith(f"/{side}/app/orbit") and cmd[-1].endswith("/" + name)
                and cmd == command(groups[label], cmd[3], cmd[-1]), f"Wrong affinity command for {name}")
        stats = check(report, groups[label], None, 42)
        wall, cpu = record["wall_ns"], record["cpu_ns"]
        require(type(wall) is int and type(cpu) is int and wall >= (stats["elapsed_us"] + stats["queue_us"]) * 1000 and cpu >= 0
                and all(record[key] == value for key, value in stats.items()), f"Invalid counters for {name}")
        if index:
            result[side].setdefault(label, []).append((wall, cpu, stats["peak_tasks"], stats["elapsed_us"], stats["queue_us"]))
    for groups_by_side in result.values():
        for label, rows in groups_by_side.items():
            wall, cpu, peak, batches, queue = zip(*rows)
            groups_by_side[label] = dict(samples=len(rows), median_ms=round(median(wall) / 1e6, 3),
                                         batches_ms=round(median(batches) / 1000, 3),
                                         queue_ms=round(median(queue) / 1000, 3),
                                         cpu_per_wall=round(sum(cpu) / sum(wall), 3), peak_tasks=max(peak))
    return dict(results=result, unavailable=sorted({"siblings", "separate"} - groups.keys()))


def run(root, folder):
    cores = topology()
    groups = masks(cores)
    apps = {side: root / side / "app/orbit" for side in SIDES}
    binaries = {side: inspect_native(app)["sha256"] for side, app in apps.items()}
    folder.mkdir(parents=True)
    records = []
    data = dict(cores=cores, masks=groups, load_before=os.getloadavg(), trials=records)
    for index, label, side, name in trials(groups):
        report = folder / name
        sample = measure(command(groups[label], apps[side], report))
        stats = check(report, groups[label], None, 42)
        records.append(dict(index=index, label=label, side=side, report=name, sha256=digest(report),
                            executable=binaries[side], **stats, **sample))
    require(topology() == cores and all(digest(apps[s]) == binaries[s] for s in SIDES),
            "CPU topology or native binaries changed during the comparison")
    data["load_after"] = os.getloadavg()
    write_json(folder / "trials.json", data)
    summary = verify(folder, binaries)
    write_json(folder / "summary.json", summary)
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.builds.resolve(strict=True), args.output.resolve())
