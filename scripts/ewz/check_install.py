"""Install and remove suite candidates in disposable profiles on the actual target."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import time

import desktop
import package_apps as apps
import software_graphics
from software_graphics import digest

STARTWIZ_SHA256 = "22f6d513c21e9c3507d1ab4d4b4ae939136881eadc643a0a2095e7f43b0417d2"


def host():
    os_name = {"Darwin": "macos", "Linux": "linux", "Windows": "windows"}[platform.system()]
    cpu = {"x86_64": "x64", "amd64": "x64", "arm64": "arm64", "aarch64": "arm64"}[
        platform.machine().lower()]
    return f"{os_name}-{cpu}"


def cleanup(work):
    # A Windows file handle can outlive the process that owned the last window.
    for attempt in range(21):
        try:
            shutil.rmtree(work)
            return
        except OSError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 145) or attempt == 20:
                raise
            time.sleep(0.25)


@contextmanager
def disposable_profile():
    work = Path(tempfile.mkdtemp(prefix="Wiz QA å "))
    try:
        yield work
    finally:
        cleanup(work)


def check(ewiz, package, name, version, expected, *, cli=None, show_desktop=False, setup=False, graphics=None):
    if cli is None:
        cli = name in apps.CLI
    app_id = "com.batchrouter." + name.lower() + (".setup" if setup else "")
    title = name + " Setup" if setup else name
    if digest(package) != expected:
        raise ValueError(f"Bad checksum for {package.name}")
    with disposable_profile() as work:
        profile = work / "profile"
        env = dict(os.environ, HOME=str(work), EXEWIZ_HOME=str(profile),
                   XDG_CONFIG_HOME=str(work / "config"), XDG_CACHE_HOME=str(work / "cache"),
                   XDG_DATA_HOME=str(work / "data"))

        def run(*args):
            result = subprocess.run([ewiz, *args], env=env, cwd=work, timeout=300,
                                    stdin=subprocess.DEVNULL, capture_output=True)
            if result.returncode:
                raise RuntimeError(f"{name} {args[0]} failed ({result.returncode}): "
                                   + result.stderr.decode(errors="replace")[-800:])
            return result.stdout.decode(errors="replace")

        message = run("install", "--yes", package)
        if f"{title} {version} ({app_id})" not in message or app_id not in run("list"):
            raise ValueError(f"Unexpected installed identity: {message!r}")
        installed, = (profile / "apps").glob("*.ewiz")
        if digest(installed) != expected:
            raise ValueError("Installed bytes differ from input")
        if cli:
            help_text = run("exec", "--yes", installed, "--", "--help")
            if "usage" not in help_text.lower():
                raise ValueError(f"{name} returned no usage on stdout")
        if show_desktop:
            observations = desktop.launch_twice(ewiz, installed, work, env)
            record = {"target": host(), "product": name, "version": version,
                      "sha256": expected, "observations": observations}
            if graphics:
                record.update(graphics)
            print(("MESA_WINDOW " if graphics else "WINDOW ") + json.dumps(record), flush=True)
        run("remove", "--yes", app_id)
        if installed.exists() or app_id in run("list") or digest(package) != expected:
            raise ValueError("Removal left a managed copy or changed the source")
    label = "MESA_PASS" if graphics else "PASS"
    print(f"{label} {host()} {name} {version} install, "
          + ("CLI help, " if cli else "") + "remove", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--target", choices=sorted(apps.TARGETS), default=host())
    parser.add_argument("--startwiz", type=Path, help="Also test the published 0.2.14 setup EWZ")
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--mesa", type=Path, help="Use a separate software-rendered test package on Windows")
    display.add_argument("--desktop", action="store_true",
                        help="On a disposable desktop, open, close and reopen each installed app")
    parser.add_argument("products", nargs="*")
    args = parser.parse_args()
    if args.target != host():
        parser.error(f"Expected {args.target}, found {host()}")
    pins = json.loads((apps.BASE / "releases.json").read_bytes())
    apps.validate(pins)
    directory = args.directory.resolve(strict=True)
    sums = {file: sha for sha, file in (line.split() for line in
            (directory / "SHA256SUMS").read_text(encoding="utf-8").splitlines())}
    if args.mesa and host() not in software_graphics.RENDERERS:
        parser.error("--mesa requires a Windows test host")
    if args.desktop or args.mesa:
        reference = {file: sha for sha, file in (line.split() for line in
                     (apps.BASE / "candidate-SHA256SUMS").read_text(encoding="ascii").splitlines())}
        if any(sums.get(file) != sha for file, sha in reference.items()):
            parser.error("Desktop checks require the reviewed candidate inventory")
    available = {name for name, pin in pins.items() if host() in pin["targets"]}
    if set(args.products) - available:
        parser.error("Unknown product or unavailable on this host")
    runner = args.ewiz.resolve(strict=True)

    def verify(package, name, version, expected, setup=False):
        check(runner, package, name, version, expected, setup=setup, show_desktop=args.desktop)
        if args.mesa:
            with tempfile.TemporaryDirectory() as work:
                variant, executable = software_graphics.pack(
                    runner, package, expected, host(), args.mesa, Path(work))
                graphics = {"base_sha256": expected, "executable_sha256": executable,
                            "renderer_sha256": software_graphics.RENDERERS[host()]}
                check(runner, variant, name, version, digest(variant), cli=False, setup=setup,
                      show_desktop=True, graphics=graphics)

    failures = []
    for name in sorted(args.products or available):
        package = directory / (name + "-Setup.ewz")
        try:
            verify(package, name, pins[name]["version"][1:], sums[package.name])
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            print(f"FAIL {name}: {exc}", flush=True)
            failures.append(name)
    if args.startwiz:
        verify(args.startwiz.resolve(strict=True), "StartWiz", "0.2.14", STARTWIZ_SHA256, setup=True)
    if failures:
        raise SystemExit("Failed: " + ", ".join(failures))


if __name__ == "__main__":
    main()
