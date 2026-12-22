"""Rehearse signed native installations of both trusted, locally built Orbit variants.

Run after orbit.py desktop. Only use fresh output from your own build. This runs
native code with your permissions. Test keys and managed profiles are temporary.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import tempfile
import time

from orbit import check_parallel
from orbit_build_checks import (EXE, WINDOWS, digest, fingerprint, inspect_native,
                                require, verify_archive, write_json)
from orbit_interaction import record
from orbit_extension import inspect_trial
from qualify_orbit import pinned, unique

APP = "org.orbitlab.rehearsal"
OLD, NEW = "1.0.0", "1.1.0"


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def limit_write(abrupt):
    import resource
    signal.signal(signal.SIGXFSZ, signal.SIG_DFL if abrupt else signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))


def exercise(ewiz, side, out, base):
    out.mkdir()
    home = base / "Orbit user"
    profile = home / "library"
    data = home / "data"
    save = data / ("Orbit Lab" if WINDOWS else "orbit-lab") / "tally.sav"
    save.parent.mkdir(parents=True)
    save.write_bytes(record(37))
    channel = base / "latest.ewz"
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(data),
               APPDATA=str(home / "roaming"), XDG_DATA_HOME=str(data),
               XDG_CONFIG_HOME=str(home / "config"), XDG_CACHE_HOME=str(home / "cache"),
               LC_ALL="C")
    app = side / "app"
    binary = app / ("orbit" + EXE)
    native = inspect_native(binary)
    require(native == read(side / "native.json"), "Native application changed")
    files = fingerprint(app)
    commands = 0
    releases = {}

    def cli(*args, user=profile, error=None, limited=None, expected=0):
        nonlocal commands
        argv = [str(ewiz), *map(str, args)]
        start = time.monotonic()
        result = sp.run(argv, cwd=base, stdin=sp.DEVNULL, capture_output=True, timeout=120,
                        env=dict(env, EXEWIZ_HOME=str(user)),
                        preexec_fn=(lambda: limit_write(limited == "kill")) if limited else None)
        stderr = result.stderr.decode("utf8", "replace")
        stdout = result.stdout.decode("utf8", "replace")
        step = dict(argv=argv, profile=user.name, elapsed_ms=round((time.monotonic()-start)*1000, 3),
                    exit=result.returncode, stdout=stdout, stderr=stderr, limited=limited)
        commands += 1
        with (out / "commands.jsonl").open("a", encoding="utf8") as log:
            log.write(json.dumps(step) + "\n")
        if limited == "kill":
            require(result.returncode == -signal.SIGXFSZ, "Expected abrupt interruption at 64 KiB")
        elif error:
            require(result.returncode == 1 and error in stderr, f"Expected {error}, got {step}")
        else:
            require(result.returncode == expected, f"Unexpected exit: {step}")
        return stdout

    def publish(name, version, publisher):
        recipe = base / (name + ".json")
        release = base / (name + ".ewz")
        write_json(recipe, dict(id=APP, name="Orbit Lab", version=version, mode="install",
                                update=str(channel), sources=[dict(target=native["target"],
                                                                 root="payload", entry=binary.name)]))
        marker = payload / "release.txt"
        marker.write_bytes(version.encode())
        cli("pack", recipe, "--platform-specific", "--sign", "--test", "-o", release,
            user=base / publisher)
        info = json.loads(cli("inspect", release))
        require(info["digest"] == digest(release) and info["id"] == APP and info["version"] == version
                and info["mode"] == "install" and info["targets"] == [native["target"]]
                and info["signer"] and info["update"] == str(channel), "Wrong package identity")
        releases[name] = info
        return release

    def installed(name):
        library = json.loads(cli("list"))
        require(len(library) == 1, "Expected exactly one installed app")
        item = library[0]
        path = Path(item["path"])
        require(item["installed"] and item["approved"] and item["updates"]
                and item["info"] == releases[name] and path.parent.samefile(profile / "apps")
                and digest(path) == releases[name]["digest"], "Managed bytes or permissions changed")
        require([f.name for f in (profile / "apps").iterdir()] == [path.name], "Partial update left behind")
        require(save.read_bytes() == record(37), "Saved tally changed")
        return path

    def launch(name, label):
        report = out / (label + ".json")
        cli("exec", APP, "--", "--suite", "full", "--case", "B09", "--report", report)
        inspect_trial(report, "B09", False, "")
        version = releases[name]["version"]
        roots = [p.parent for p in (profile / "runtime").glob("*/release.txt")
                 if p.read_bytes() == version.encode()]
        require(len(roots) == 1, "Unexpected number of staged copies")
        root = roots[0]
        require(fingerprint(root) == {**files, "release.txt": digest(root / "release.txt")},
                "Wrong staged payload")
        require(cli("exec", APP, "--", "--count", "37", "add", "undo", "add") == "38\n",
                "Wrong installed tally output")
        installed(name)
        return root

    def remove(path, runtime):
        cli("remove", APP, "--yes")
        require(json.loads(cli("list")) == [] and not path.exists() and not runtime.exists()
                and not list((profile / "receipts").iterdir()), "Managed files survived removal")
        require(save.read_bytes() == record(37), "Removal lost the tally")

    require(json.loads(cli("list")) == [], "Expected an empty profile")
    payload = base / "payload"
    shutil.copytree(app, payload)
    old = publish("original", OLD, "publisher")
    new = publish("upgrade", NEW, "publisher")
    other = publish("other", NEW, "other-publisher")
    require(releases["original"]["signer"] == releases["upgrade"]["signer"]
            != releases["other"]["signer"], "Invalid signing controls")
    partial = profile / "apps/.exewiz-managed-copy.part"
    if not WINDOWS:
        cli("install", old, "--yes", "--updates", limited="kill")
        require(partial.read_bytes() == old.read_bytes()[:65536] and json.loads(cli("list")) == [],
                "Interrupted install exposed an application")
    cli("install", old, "--yes", "--updates")
    path = installed("original")
    runtime = launch("original", "first")
    # Change a data file only. ExeWiz should save the damaged tree and restage from verified bytes.
    (runtime / "assets/limit.txt").write_bytes(b"damaged")
    launch("original", "repaired")
    copies = list((profile / "saved").glob("*/app/assets/limit.txt"))
    require(len(copies) == 1 and copies[0].read_bytes() == b"damaged", "Lost modified file")
    data_bytes = bytearray(new.read_bytes())
    channel.write_bytes(data_bytes[:len(data_bytes)//2])
    cli("update", APP, error="Update did not pass verification")
    installed("original")
    data_bytes[len(data_bytes)//2] ^= 1
    channel.write_bytes(data_bytes)
    cli("update", APP, error="Update did not pass verification")
    installed("original")
    shutil.copyfile(other, channel)
    cli("update", APP, error="Publisher signing key differs")
    installed("original")
    shutil.copyfile(new, channel)
    if not WINDOWS:
        require(channel.stat().st_size > 65536, "Fixture too small for partial write")
        cli("update", APP, limited="kill")
        require(partial.read_bytes() == channel.read_bytes()[:65536] and digest(path) == digest(old),
                "Expected only the incomplete copy to contain the first 64 KiB")
        require(json.loads(cli("list"))[0]["info"] == releases["original"], "Interrupted update became active")
        cli("update", APP, limited="error", error="File too large")
        installed("original")
    launch("original", "after-rejections")
    cli("update", APP)
    require(installed("upgrade").samefile(path), "Update moved the managed copy")
    upgraded = launch("upgrade", "upgraded")
    # P08 reports incomplete until the external race and leak checks are available.
    for serial in (True, False):
        name = "serial" if serial else "auto"
        report = out / (name + ".json")
        cli("exec", APP, "--", "--suite", "full", "--case", "P08", "--seed", "42",
            *(["--jobs", "1"] if serial else []), "--report", report, expected=3)
        check_parallel(report, serial)
    shutil.copyfile(old, channel)
    cli("update", APP, error="Refusing an older")
    installed("upgrade")
    remove(path, upgraded)
    cli("install", old, "--yes", "--updates")
    restored = installed("original")
    remove(restored, launch("original", "rollback"))
    require(not list((profile / "runtime").iterdir()), "Unexpected runtime left after rollback and removal")
    require(copies[0].read_bytes() == b"damaged" and fingerprint(app) == files
            and all(digest(base / (key + ".ewz")) == info["digest"] for key, info in releases.items()),
            "Changed an original file or lost a preserved file")
    write_json(out / "results.json", dict(source=pinned(), native=native, files=files, releases=releases,
               runner=digest(ewiz), commands=commands, tally_hex=save.read_bytes().hex(),
               partial_write=not WINDOWS, status="pass"))


def verify(out, side, host, pin):
    """Replay the recorded package identities, exit statuses and native reports offline."""
    summary = read(out / "results.json")
    linux = host.startswith("linux-")
    require(summary["status"] == "pass" and summary["source"] == pin
            and summary["native"] == read(side / "native.json") and summary["native"]["target"] == host
            and summary["files"] == fingerprint(side / "app") and summary["tally_hex"] == record(37).hex()
            and summary["partial_write"] == linux, "Wrong installer result, source, application or tally")
    rows = [json.loads(line, object_pairs_hook=unique)
            for line in (out / "commands.jsonl").read_text(encoding="utf8").splitlines()]
    require(len(rows) == summary["commands"], "Incomplete command history")
    releases = summary["releases"]
    before, after, other = (releases[k] for k in ("original", "upgrade", "other"))
    require([json.loads(r["stdout"]) for r in rows if r["argv"][1] == "inspect"] == [before, after, other]
            and before["signer"] and before["signer"] == after["signer"] != other["signer"]
            and len({r["digest"] for r in releases.values()}) == 3
            and all(r["id"] == APP and r["targets"] == [host] and r["mode"] == "install"
                    and r["update"] == before["update"] for r in releases.values())
            and [r["version"] for r in (before, after, other)] == [OLD, NEW, NEW],
            "Unexpected installation channel")
    failures = [("update", 1, "Update did not pass verification")] * 2
    failures.append(("update", 1, "Publisher signing key differs"))
    if linux:
        failures.insert(0, ("install", -25, ""))
        failures.extend([("update", -25, ""), ("update", 1, "File too large")])
    failures.append(("update", 1, "Refusing an older"))
    rejected = [r for r in rows if r["exit"] and r["argv"][1] != "exec"]
    require(len(rejected) == len(failures) and all(
        r["argv"][1] == op and r["exit"] == code and message in r["stderr"]
        for r, (op, code, message) in zip(rejected, failures)), "Wrong installer rejection or interruption")
    active = None
    launches = []
    changes = []
    for row in rows:
        op = row["argv"][1]
        if not row["exit"] and op in ("install", "update", "remove"):
            active = {"install": before, "update": after, "remove": None}[op]
            changes.append(op)
        if op == "list":
            apps = json.loads(row["stdout"])
            require((not active and apps == []) or
                    (active and len(apps) == 1 and apps[0]["info"] == active
                     and all(apps[0][key] for key in ("installed", "approved", "updates"))),
                    "Wrong active package or permissions")
        if op == "exec":
            require(active and row["argv"][2:4] == [APP, "--"], "Invalid managed launch")
            args = row["argv"][4:]
            if args[:4] == ["--suite", "full", "--case", "P08"]:
                serial = "--jobs" in args
                name = ("serial" if serial else "auto") + ".json"
                report = read(out / name)
                require(row["exit"] == 3 and active == after and report["selection"] == "P08"
                        and report["running"] is False and report["seed"] == 42
                        and len(report["cases"]) == 1 and report["cases"][0]["status"] == "blocked"
                        and args[4:-1] == ["--seed", "42", *(["--jobs", "1"] if serial else []), "--report"]
                        and args[-1].replace("\\", "/").split("/")[-1] == name, "Wrong installed worker trial")
                check_parallel(out / name, serial)
                launches.append((NEW, name))
                continue
            require(row["exit"] == 0, "Installed command failed")
            if args[0] == "--count":
                require(args == ["--count", "37", "add", "undo", "add"] and row["stdout"] == "38\n",
                        "Wrong installed tally")
                launches.append((active["version"], "count"))
            else:
                require(args[:-1] == ["--suite", "full", "--case", "B09", "--report"],
                        "Wrong installed command")
                launches.append((active["version"], args[-1].replace("\\", "/").split("/")[-1]))
    require(changes == ["install", "update", "remove", "install", "remove"]
            and rows[-1]["argv"][1] == "list", "Incomplete recovery history")
    expected = []
    for label in ("first", "repaired", "after-rejections", "upgraded", "rollback"):
        version = NEW if label == "upgraded" else OLD
        expected.extend([(version, label + ".json"), (version, "count")])
        if label == "upgraded":
            expected.extend([(NEW, "serial.json"), (NEW, "auto.json")])
        inspect_trial(out / (label + ".json"), "B09", False, "")
    require(launches == expected, "Missing or out-of-order installed launches")
    return dict(commands=len(rows), rejected=len(rejected), partial_write=linux,
                workers=read(out / "auto.json")["parallel"], serial=read(out / "serial.json")["parallel"],
                runner_sha256=summary["runner"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path, help="Local output directory from orbit.py desktop")
    parser.add_argument("--ewiz", required=True, type=Path)
    args = parser.parse_args()
    build = args.build.resolve()
    sources = read(build / "direct/sources.json")
    require(sources == read(build / "packaged/sources.json"), "Different sources")
    verify_archive(build / "Orbit-cpp.ewz", sources, pinned())
    for name in ("direct", "packaged"):
        with tempfile.TemporaryDirectory(prefix="Install Orbit ") as folder:
            exercise(args.ewiz.resolve(strict=True), build / name, build / (name + "-install"), Path(folder))
        verify(build / (name + "-install"), build / name, read(build / name / "native.json")["target"], pinned())
        print(f"{name} signed install, repair, upgrade, rollback and removal passed")


if __name__ == "__main__":
    main()
