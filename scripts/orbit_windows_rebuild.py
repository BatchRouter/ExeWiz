"""Rebuild Orbit in a second Windows job. Replay downloaded files without executing them."""
import argparse
from pathlib import Path
import re
import subprocess as sp

from orbit import SOURCE, build_workspace, compile_desktop, stage_project
from orbit_build_checks import fingerprint, host_target, native_target, require, reviewed_sources, write_json
from orbit_repro import read, verify
from qualify_orbit import pinned

HOSTS = ("windows-x64", "windows-arm64")


def rebuild(out):
    require(host_target() in HOSTS, "A native Windows host is required")
    require(not out.is_relative_to(SOURCE), "Keep output outside Orbit sources")
    out.mkdir(parents=True)
    pin = pinned()
    sources = reviewed_sources(SOURCE, pin)
    for name, dirname in (("repeat", "normal source"), ("moved", "other project")):
        folder = out / name
        folder.mkdir()
        with build_workspace(out, stable=True) as work:
            root = work / dirname
            stage_project(SOURCE, root)
            write_json(folder / "sources.json", reviewed_sources(root, pin, folder))
            _, app, exe = compile_desktop(root / "desktop", folder)
            trial = sp.run([app / exe, "--count", "41", "add"], cwd=folder, capture_output=True, timeout=30)
            require(trial.returncode == 0 and trial.stdout in (b"42\n", b"42\r\n") and not trial.stderr,
                    "Unexpected independent tally result")
            (folder / "count.txt").write_bytes(trial.stdout)
    require(fingerprint(SOURCE) == sources, "Original project changed during the repeat")


def symbols(folder):
    data = (folder / "orbit.map").read_bytes()
    ids = set(re.findall(rb"\?A0x[a-f0-9]{8}|lambda_[a-f0-9]{32}", data))
    require(ids, "No MSVC symbol identifiers in the link map")
    return ids


def compare_jobs(original, replica, host, pin, sources):
    require(host in HOSTS, "Unexpected Windows CPU")
    verify(original, pin)
    trees, jobs, ids = {}, {}, {}
    compiler = (original / "direct/toolchain.txt").read_bytes()
    require(b"MSVC " in compiler, "Expected MSVC version and flags")
    for side in ("direct", "packaged", "repeat", "moved"):
        extra = side in ("repeat", "moved")
        folder = (replica if extra else original) / side
        require(read(folder / "sources.json") == sources, f"Source mismatch in {side}")
        require((folder / "toolchain.txt").read_bytes() == compiler, f"Toolchain changed in {side}")
        jobs[side] = read(folder / "workspace.json")
        ids[side] = symbols(folder)
        app = folder / "app"
        require(not app.is_symlink() and native_target((app / "orbit.exe").read_bytes()) == host,
                f"Wrong machine in {side}")
        trees[side] = fingerprint(app)
        require(read(folder / "native.json") == dict(name="orbit.exe", target=host, sha256=trees[side]["orbit.exe"]),
                f"Native digest mismatch in {side}")
        if extra:
            require((folder / "count.txt").read_bytes() in (b"42\n", b"42\r\n"), f"Tally mismatch in {side}")
    baseline = jobs["direct"]
    require(all(baseline[k] for k in ("revision", "run", "job", "attempt")), "Missing CI provenance")
    for side, job in jobs.items():
        require(job["revision"] == baseline["revision"] and job["run"] == baseline["run"]
                and job["attempt"] and re.fullmatch("[a-f0-9]{64}", job["root_sha256"]),
                f"Invalid run or root in {side}")
        require(job["job"] == ("rebuild_windows" if side in ("repeat", "moved") else "compare"),
                f"Unexpected job for {side}")
    require(jobs["direct"] == jobs["packaged"] and jobs["repeat"]["root_sha256"] == baseline["root_sha256"],
            "Stable path changed")
    require(jobs["repeat"]["attempt"] == jobs["moved"]["attempt"]
            and jobs["moved"]["root_sha256"] != baseline["root_sha256"], "Missing path control")
    require(trees["direct"] == trees["repeat"], "Native application differs across Windows jobs")
    require(ids["direct"] == ids["packaged"] == ids["repeat"], "MSVC identifiers changed at the fixed path")
    direct, moved = trees["direct"], trees["moved"]
    require(direct.keys() == moved.keys(), "Different application inventory in the moved build")
    return dict(host=host, jobs=jobs, files=direct, toolchain=compiler.decode().splitlines(),
                moved_files=moved, moved_differences=[k for k in direct if direct[k] != moved[k]],
                changed_identifiers=len(ids["direct"] - ids["moved"]),
                added_identifiers=len(ids["moved"] - ids["direct"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--verify", type=Path, help="Replay artifacts and write the resulting JSON file")
    args = parser.parse_args()
    if args.verify is None:
        rebuild(args.folder.resolve())
        return
    sources = fingerprint(SOURCE)
    results = {}
    for host in HOSTS:
        results[host] = compare_jobs(args.folder / ("orbit-" + host), args.folder / ("repeat-" + host),
                                     host, pinned(), sources)
        print(host, len(results[host]["files"]), "matching files across jobs. Moved differences",
              results[host]["moved_differences"], "changed identifiers", results[host]["changed_identifiers"])
    write_json(args.verify, results)


if __name__ == "__main__":
    main()
