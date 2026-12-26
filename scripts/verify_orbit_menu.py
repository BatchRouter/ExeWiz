"""Install trusted local Linux builds and activate their generated menu entries in Xvfb.

Use the output of orbit.py desktop and separately built ewiz and ExeWiz binaries.
Requires gio, dbus-run-session, Xvfb, xauth, xdotool, Pillow and software OpenGL.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import shutil
import subprocess as sp
import sys
import tempfile
import time

from orbit_build_checks import digest, fingerprint, inspect_native, require, verify_archive, write_json
from orbit_install import APP, OLD, NEW, read
from orbit_interaction import Window, record, until, value_image
from qualify_orbit import pinned


class MenuProcess:
    """Track only the app that opened on this private X server."""
    def __init__(self, profile, binary):
        def find():
            return sp.run(["xdotool", "search", "--onlyvisible", "--name", "^Orbit Lab - C\\+\\+$"],
                          capture_output=True, text=True, timeout=4).stdout.split()
        ids = until(find, "Menu launch did not open Orbit Lab", 30)
        require(len(ids) == 1, "Ambiguous menu launch")
        self.pid = int(sp.check_output(["xdotool", "getwindowpid", ids[0]], timeout=4))
        self.handle = os.pidfd_open(self.pid)
        self.exe = Path(f"/proc/{self.pid}/exe").resolve(strict=True)
        require(self.exe.parent.parent == profile / "runtime" and digest(self.exe) == digest(binary),
                "Menu launched an unexpected program")

    def poll(self):
        return 0 if select.select([self.handle], [], [], 0)[0] else None


def exercise(side, out, cli, launcher):
    home = Path(os.environ["HOME"])
    profile = Path(os.environ["EXEWIZ_HOME"])
    save = Path(os.environ["XDG_DATA_HOME"]) / "orbit-lab/tally.sav"
    app = side / "app"
    binary = app / "orbit"
    require(inspect_native(binary) == read(side / "native.json"), "Wrong native binary")
    personal = profile / "launcher/ExeWiz"
    personal.parent.mkdir(parents=True)
    shutil.copy2(launcher, personal)
    entry = profile / "test-desktop/applications" / f"com.batchrouter.ExeWiz.app.{APP}.desktop"
    channel = home / "latest.ewz"
    payload = home / "payload"
    shutil.copytree(app, payload)
    commands = []
    steps = []
    frames = {}

    def run(*args, publisher=False):
        env = os.environ.copy()
        if publisher:
            env["EXEWIZ_HOME"] = str(home / "publisher")
        start = time.monotonic()
        result = sp.run(args, cwd=home, stdout=sp.PIPE, stderr=sp.STDOUT, stdin=sp.DEVNULL,
                        timeout=100, env=env, text=True)
        commands.append(dict(argv=list(map(str, args)), output=result.stdout, exit=result.returncode,
                             elapsed_ms=round((time.monotonic()-start)*1000, 3)))
        write_json(out / "commands.json", commands)
        require(result.returncode == 0, f"Command failed: {args} {result.stdout}")
        return result.stdout

    def open_menu(archive, count):
        require(entry.is_file(), "No managed shortcut")
        shutil.copyfile(entry, out / f"entry-{count}.txt")
        shutil.copyfile(archive, channel)
        # GIO may pass its output descriptors to the app. Avoid pipes that wait for it to close.
        with (out / f"launch-{count}.log").open("w") as log:
            start = time.monotonic()
            argv = ["gio", "launch", str(entry)]
            sp.run(argv, cwd=home, check=True, stdout=log, stderr=sp.STDOUT, stdin=sp.DEVNULL, timeout=15)
            commands.append(dict(argv=argv, log=Path(log.name).name, exit=0,
                                 elapsed_ms=round((time.monotonic()-start)*1000, 3)))
        process = MenuProcess(profile, binary)
        try:
            window = Window(process)
            item, = json.loads(run(cli, "list"))
            version = item["info"]["version"]
            files = fingerprint(process.exe.parent)
            require(item["approved"] and item["updates"] and item["installed"]
                    and item["info"]["digest"] == digest(archive) and item["info"]["id"] == APP
                    and files == {**fingerprint(app), "release.txt": sha256(version.encode()).hexdigest()},
                    "Unexpected runtime files, version or consent")
            before = window.frame()
            before.save(out / f"before-{count}.png")
            if count:
                require(save.read_bytes() == record(count) and value_image(before) == frames[count],
                        "Saved tally did not reopen")
            window.input((791, 174))
            until(lambda: save.is_file() and save.read_bytes() == record(count + 1), "Add was not saved")
            until(lambda: value_image(window.frame()) != value_image(before), "Tally did not redraw")
            after = window.frame()
            after.save(out / f"after-{count}.png")
            frames[count + 1] = value_image(after)
            steps.append(dict(version=version, pid=process.pid, files=files,
                              package_sha256=digest(archive), tally=save.read_bytes().hex()))
            window.input("Escape")
            until(lambda: process.poll() is not None, "Application did not close", 15)
        finally:
            os.close(process.handle)

    for version in (OLD, NEW):
        (payload / "release.txt").write_text(version)
        recipe = home / "recipe.json"
        write_json(recipe, dict(id=APP, name="Orbit Lab", mode="install", version=version, update=str(channel),
                                sources=[dict(target=inspect_native(binary)["target"], root="payload", entry="orbit")]))
        run(cli, "pack", recipe, "--test", "--platform-specific", "--sign", "-o",
            home / (version + ".ewz"), publisher=True)
    old, new = (home / (v + ".ewz") for v in (OLD, NEW))
    for count, archive in enumerate((old, new, old)):
        if archive == old:
            run(cli, "install", old, "--yes", "--updates")
        open_menu(archive, count)
        if count:
            run(cli, "remove", APP, "--yes")
            require(not entry.exists() and save.read_bytes() == record(count + 1),
                    "Removal retained a shortcut or lost a tally")
    require([s["version"] for s in steps] == [OLD, NEW, OLD] and len(set(frames.values())) == 3,
            "Upgrade, rollback or visible tally check failed")
    write_json(out / "menu.json", dict(source=pinned(), cli=digest(cli), launcher=digest(launcher),
              steps=steps, shortcut_removed=True, status="pass"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--ewiz", required=True, type=Path)
    parser.add_argument("--launcher", required=True, type=Path)
    args = parser.parse_args()
    build = args.build.resolve(strict=True)
    for name in ("direct", "packaged"):
        side = build / name
        verify_archive(build / "Orbit-cpp.ewz", read(side / "sources.json"), pinned())
        out = build / (name + "-menu")
        out.mkdir(mode=0o700)
        with tempfile.TemporaryDirectory(prefix="Orbit menu ") as work:
            env = os.environ.copy()
            for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
                env.pop(key, None)
            env.update(HOME=work, XDG_DATA_HOME=work+"/data", XDG_CONFIG_HOME=work+"/config",
                       XDG_CACHE_HOME=work+"/cache", XDG_RUNTIME_DIR=work, EXEWIZ_HOME=work+"/library",
                       LIBGL_ALWAYS_SOFTWARE="1")
            sp.run(["xvfb-run", "-a", "-s", "-screen 0 1280x920x24 -noreset -nolisten tcp",
                    "dbus-run-session", "--", sys.executable, "-B", "-c",
                    "import sys; from pathlib import Path; from verify_orbit_menu import exercise; "
                    "exercise(*map(Path,sys.argv[1:]))", side, out, args.ewiz.resolve(strict=True),
                    args.launcher.resolve(strict=True)], env=env, cwd=Path(__file__).resolve().parent,
                   timeout=360, check=True)
        print(f"{name} Linux menu launches and tally recovery passed")


if __name__ == "__main__":
    main()
