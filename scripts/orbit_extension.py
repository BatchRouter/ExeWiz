"""Audit the native extension and the app's response to a missing dependency."""
import json
from pathlib import Path
import platform
import shutil
import subprocess as sp
from zipfile import ZipFile

from orbit_build_checks import digest, require, write_json
from qualify_orbit import unique


def library(system):
    return {"Windows": "orbit_extension.dll", "Darwin": "liborbit_extension.dylib",
            "Linux": "liborbit_extension.so"}[system]


def check_exports(data, windows):
    rows = {row["id"]: row for row in data["cases"]}
    widths = "8/4/8" if windows else "8/8/8"
    for case, values in {
        "B09": ("C/C, C++/C, C/C++", "record 24, offsets 0/8/16", f"pointer/long/size_t {widths}",
                "sums 55/50, float4", "guarded 4100ff, free once", "sync and worker callbacks 8/9/10 drained",
                "private symbol hidden"),
        "B10": ("C boundary status 17", "inner then outer cleanup", "retry 42",
                "generated int/double", "async RTTI"),
    }.items():
        require(case in rows and rows[case]["status"] == "pass"
                and all(part in rows[case]["observed"] for part in values), f"Missing {case} extension results")


def check_android(path):
    with ZipFile(path) as apk:
        for abi in ("arm64-v8a", "x86_64"):
            for name in ("liborbit.so", "liborbit_extension.so"):
                require(apk.namelist().count(f"lib/{abi}/{name}") == 1, f"Expected one {name} for {abi}")


def inspect_trial(path, case, missing, name):
    doc = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(doc["selection"] == case and doc["running"] is False and len(doc["cases"]) == 1,
            "Incomplete dependency trial")
    row = doc["cases"][0]
    require(row["id"] == case and row["status"] == ("fail" if missing else "pass"),
            "Unexpected extension outcome")
    if missing:
        require(row["observed"] == "cannot load " + name, "Missing library diagnostic")
    return row


def verify(folder, executable, system):
    name = library(system)
    report = json.loads((folder / "results.json").read_bytes(), object_pairs_hook=unique)
    require(report["binary"] == digest(executable) and report["library"] == digest(executable.parent / name),
            "Extension or caller changed")
    for mode in ("Debug", "Release"):
        log = (folder / f"{mode}.log").read_text()
        require("B09 pass " in log and "B10 pass " in log and "Rejected wrong layout" in log,
                f"Missing {mode} native controls")
    expected = []
    for missing in (True, False):
        for case in ("B09", "B10"):
            file = ("missing-" if missing else "restored-") + case + ".json"
            row = inspect_trial(folder / file, case, missing, name)
            expected.append(dict(report=file, exit=1 if missing else 0, row=row))
    require(report["trials"] == expected, "Dependency trace differs from case exports")
    check_exports({"cases": [trial["row"] for trial in expected[2:]]}, system == "Windows")


def exercise(project, build, relocated, executable, out):
    """The working directory has a valid decoy throughout the missing-library test."""
    out.mkdir()
    system = platform.system()
    name = library(system)
    probe = "orbit_abi_test" + (".exe" if system == "Windows" else "")
    debug = build.parent / "abi-debug"
    for command in (["cmake", "-S", project.parent / "core/abi", "-B", debug, "-DCMAKE_BUILD_TYPE=Debug", "-DCMAKE_CXX_STANDARD=14"],
                    ["cmake", "--build", debug, "--config", "Debug", "--parallel", "2"]):
        sp.run(command, check=True, timeout=180)
    for mode, directory in (("Debug", debug), ("Release", build)):
        with (out / f"{mode}.log").open("wb") as stream:
            sp.run([directory / probe], cwd=relocated.parent, stdout=stream, stderr=sp.STDOUT,
                   check=True, timeout=30)
    app = relocated / executable
    lib = relocated / name
    report = dict(binary=digest(app), library=digest(lib), trials=[])
    decoy = relocated.parent / name
    shutil.move(lib, decoy)
    try:
        for missing in (True, False):
            if not missing:
                shutil.copy2(decoy, lib)
            for case in ("B09", "B10"):
                path = out / (("missing-" if missing else "restored-") + case + ".json")
                result = sp.run([app, "--suite", "full", "--case", case, "--report", path],
                                cwd=relocated.parent, stdin=sp.DEVNULL, timeout=30)
                require(result.returncode == (1 if missing else 0), f"Unexpected {case} exit")
                row = inspect_trial(path, case, missing, name)
                report["trials"].append(dict(report=path.name, exit=result.returncode, row=row))
                write_json(out / "results.json", report)
    finally:
        if not lib.exists():
            shutil.copy2(decoy, lib)
        decoy.unlink()
    verify(out, app, system)
