"""Check the desktop terminal contract directly and through a pinned local EWZ recipe."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import time

import orbit_tui

from orbit_build_checks import digest, inspect_native, require, write_json
from orbit_controls import fixture, oracle, read_report
from qualify_orbit import pinned

RECORD = ["--transform-stdio"]
STREAM = ["--count", "41", "--stream"]
FILE = ["--transform", "input 'Å' 🧭.bin", "output 雪.bin"]
REPORT = ["--suite", "full", "--case", "P05", "--report", "saved results/result 雪.json"]
CHANNELS = ("stdin", "stdout")
MODES = ("native", "ewz")


def exchange(args, data, status, stdout, stderr):
    return dict(argv=args, stdin_hex=data.hex(), exit=status, stdout_hex=stdout.hex(), stderr_hex=stderr.hex())


def expected(windows):
    line = b"\r\n" if windows else b"\n"
    raw = fixture(42)
    error = b"Expected one complete 2000-byte media record." + line
    tty = b"Redirect both input and output before transforming binary data." + line
    cases = [exchange(FILE, b"", 0, b"", b""), exchange(REPORT, b"", 3, b"", b""),
             exchange(STREAM, b"add\r\nundo\nreset\n", 0, b"41\n42\n41\n0\n", b""),
             exchange(RECORD, raw, 0, oracle(raw), b"")]
    for bad in (b"", raw[:-1], raw + b"x", b"!" + raw[1:]):
        cases.append(exchange(RECORD, bad, 2, b"", error))
    for channel in CHANNELS:
        cases.append(dict(exchange(RECORD, b"" if channel == "stdin" else raw, 2, b"", tty), tty=channel))
    return cases


def windows_members():
    pids = (ctypes.c_ulong * 16)()
    count = ctypes.windll.kernel32.GetConsoleProcessList(pids, len(pids))
    require(0 < count <= len(pids), "No isolated console or unexpected clients")
    return set(pids[:count])


def windows_interrupt(command, cwd):
    # This helper owns a fresh console. Never send a control event into the caller's console.
    kernel = ctypes.windll.kernel32
    require(windows_members() == {os.getpid()}, "Expected a private console")
    require(kernel.SetConsoleCtrlHandler(None, False), "Could not enable Ctrl+C for child")
    with sp.Popen(command + STREAM, cwd=cwd, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE) as child:
        with ThreadPoolExecutor(max_workers=1) as reader:
            try:
                ready = reader.submit(child.stdout.readline, 8).result(timeout=12)
                require(ready == b"41\n" and child.poll() is None, "Counter did not become ready")
                members = windows_members()
                require({os.getpid(), child.pid} <= members and len(members) == (3 if len(command) > 1 else 2),
                        "Unexpected private console peers")
                require(kernel.SetConsoleCtrlHandler(None, True), "Could not protect the controller")
                require(kernel.GenerateConsoleCtrlEvent(0, 0), "Ctrl+C event failed")
                status = child.wait(timeout=10)
                deadline = time.monotonic() + 5
                while windows_members() != {os.getpid()}:
                    require(time.monotonic() < deadline, "A console process survived Ctrl+C")
                    time.sleep(.025)
                require(not child.stdout.read(1) and not child.stderr.read(1), "Unexpected interrupt output")
                return dict(ready=ready.hex(), exit=status, clients=len(members)-1, remaining=0)
            finally:
                if child.poll() is None:
                    sp.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], capture_output=True, timeout=10)
                    child.kill()


def posix_interrupt(command, cwd):
    import pty
    import select
    pid, fd = pty.fork()
    if not pid:
        try:
            os.chdir(cwd)
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            os.execv(command[0], command + STREAM)
        finally:
            os._exit(127)
    try:
        deadline = time.monotonic() + 12
        ready = b""
        while len(ready) < 4:
            require(select.select([fd], [], [], max(0, deadline - time.monotonic()))[0], "No counter prompt")
            ready += os.read(fd, 16)
        require(ready == b"41\r\n" and os.tcgetpgrp(fd) == pid, "Wrong prompt or foreground group")
        os.write(fd, b"\x03")
        while True:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                pid = None
                try:
                    os.killpg(done, 0)
                except ProcessLookupError:
                    break
                raise ValueError("A foreground process survived Ctrl+C")
            require(time.monotonic() < deadline, "Counter survived Ctrl+C")
            time.sleep(.01)
        return dict(ready=ready.hex(), exit=os.waitstatus_to_exitcode(status), clients=1, remaining=0)
    finally:
        if pid:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
        os.close(fd)


def terminal(command, cwd, channel):
    data = b"" if channel == "stdin" else fixture(42)
    if os.name == "nt":
        import msvcrt
        fd = os.open("CONIN$" if channel == "stdin" else "CONOUT$", os.O_RDWR | os.O_BINARY)
        master = None
    else:
        import select
        master, fd = os.openpty()
    try:
        if os.name == "nt":
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(fd))
            require(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(ctypes.c_ulong())),
                    "Not a console device")
        opts = dict(stdin=fd, stdout=sp.PIPE) if channel == "stdin" else dict(input=data, stdout=fd)
        result = sp.run(command + RECORD, cwd=cwd, stderr=sp.PIPE, timeout=12, **opts)
        if master is not None:
            require(not select.select([master], [], [], 0)[0], "Wrote binary data to terminal")
        return dict(exchange(RECORD, data, result.returncode, result.stdout or b"", result.stderr), tty=channel)
    finally:
        os.close(fd)
        if master is not None:
            os.close(master)

def run_side(folder, app, package, runner):
    folder.mkdir()
    target = inspect_native(app)
    recipe = dict(build=[], run=[str(app)], installed_sha256=target["sha256"])
    path = folder / "local.json"
    write_json(path, recipe)
    trials, screens = {}, {}
    for mode in MODES:
        cwd = folder / mode / "Caller Å雪 🧭"
        (cwd / "saved results").mkdir(parents=True)
        command = [str(app)] if mode == "native" else [
            str(runner), "lab", "run-project", str(package), "--sha256", pinned(), "--recipe", str(path), "--"]
        (cwd / FILE[1]).write_bytes(fixture(42))
        events = []
        for case in expected(os.name == "nt")[:-2]:
            data = bytes.fromhex(case["stdin_hex"])
            result = sp.run(command + case["argv"], input=data, capture_output=True, timeout=15, cwd=cwd)
            events.append(exchange(case["argv"], data, result.returncode, result.stdout, result.stderr))
        for channel in CHANNELS:
            events.append(terminal(command, cwd, channel))
        interrupt = (windows_interrupt if os.name == "nt" else posix_interrupt)(command, cwd)
        trials[mode] = dict(command=command, events=events, interrupt=interrupt)
        write_json(folder / "exchanges.json", dict(binary=target, package=digest(package),
                                                   runner=digest(runner), trials=trials))
        screens[mode] = orbit_tui.exercise(command, cwd, windows_members)
        write_json(folder / "tui.json", dict(binary=target, package=digest(package),
                                            runner=digest(runner), trials=screens))
    orbit_tui.replay(folder / "tui.json", target, pinned(), digest(runner))
    require(inspect_native(app) == target, "Application changed during tests")
    verify(folder, target, pinned(), digest(runner))


def verify(folder, binary, package, runner):
    doc = read_report(folder / "exchanges.json")
    recipe = read_report(folder / "local.json")
    require(doc["binary"] == binary and doc["package"] == package and doc["runner"] == runner,
            "Terminal evidence has different inputs")
    windows = binary["target"].startswith("windows-")
    require(set(doc["trials"]) == set(MODES), "Missing terminal comparison")
    app, = recipe["run"]
    require(recipe == dict(build=[], run=[app], installed_sha256=binary["sha256"]) and
            app.replace("\\", "/").endswith("/app/" + binary["name"]), "Wrong installed application")
    for mode in MODES:
        cwd = folder / mode / "Caller Å雪 🧭"
        trial = doc["trials"][mode]
        cmd = trial["command"]
        if mode == "native":
            require(cmd == [app], "Wrong native command")
        else:
            tool = "ewiz.exe" if windows else "ewiz"
            require(len(cmd) == 9 and cmd[0].replace("\\", "/").endswith("/" + tool) and cmd[1:3] == ["lab", "run-project"] and
                    cmd[4:7] == ["--sha256", package, "--recipe"] and cmd[-1] == "--"
                    and cmd[3].replace("\\", "/").endswith("/Orbit-cpp.ewz")
                    and cmd[7].replace("\\", "/").endswith("/local.json"), "Wrong EWZ command")
        want = expected(windows)
        require(len(trial["events"]) == len(want), "Incomplete terminal transcript")
        for i, (actual, case) in enumerate(zip(trial["events"], want)):
            require(type(actual.get("exit")) is int and actual == case, f"{mode} exchange {i} differed")
        stop = trial["interrupt"]
        require(type(stop.get("clients")) is int and type(stop.get("remaining")) is int and stop == dict(
            ready=(b"41\n" if windows else b"41\r\n").hex(), exit=0xc000013a if windows else -signal.SIGINT,
            clients=2 if windows and mode == "ewz" else 1, remaining=0), f"{mode} Ctrl+C failed: {stop}")
        require((cwd / FILE[1]).read_bytes() == fixture(42) and (cwd / FILE[2]).read_bytes() == oracle(fixture(42)),
                "Relative paths or transformed bytes differ")
        report = read_report(cwd / REPORT[-1])
        require(report["selection"] == "P05" and report["running"] is False and
                [(r["id"], r["status"]) for r in report["cases"]] == [("P05", "pending")],
                "Missing independent caller report")
    return dict(launches=2, exchanges=2*len(want), interrupts=2, status="pass")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--ewiz", required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    package = root / "Orbit-cpp.ewz"
    runner = args.ewiz.resolve(strict=True)
    require(digest(package) == pinned(), "Wrong package")
    for name in ("direct", "packaged"):
        side = root / name
        app = side / "app" / ("orbit.exe" if os.name == "nt" else "orbit")
        run_side(side / "terminal", app, package, runner)
        print(name, "passed terminal checks")


if __name__ == "__main__":
    if os.name == "nt" and sys.argv[1:2] != ["--private-console"]:
        info = sp.STARTUPINFO()
        info.dwFlags |= sp.STARTF_USESHOWWINDOW
        info.wShowWindow = sp.SW_HIDE
        # Forward diagnostics from the hidden console, including its original traceback.
        result = sp.run([sys.executable, "-B", __file__, "--private-console", *sys.argv[1:]],
                        startupinfo=info, creationflags=sp.CREATE_NEW_CONSOLE,
                        stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=480)
        sys.stdout.buffer.write(result.stdout)
        raise SystemExit(result.returncode)
    else:
        if os.name == "nt":
            del sys.argv[1]
        main()
