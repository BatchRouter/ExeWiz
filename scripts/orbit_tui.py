"""Drive Orbit in disposable PTYs or an isolated Windows console. Never use the caller's terminal."""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
import os
from pathlib import Path
import re
import struct
import subprocess as sp
import tempfile
import time

from orbit_build_checks import require
from orbit_controls import read_report
from qualify_orbit import IDS, catalog

WIDE = (76, 14)
SMALL = (24, 4)
ENTER = b"\x1b[?1049h"
LEAVE = b"\x1b[0m\x1b[?1049l"
DRAW = b"\x1b[H\x1b[2J"


def until(check, timeout=15):
    end = time.monotonic() + timeout
    while True:
        result = check()
        if result:
            return result
        require(time.monotonic() < end, "Terminal did not reach expected state")
        time.sleep(.015)


class Pty:
    def __init__(self):
        self.master, self.slave = os.openpty()
        self.output = b""

    def close(self):
        os.close(self.master)
        os.close(self.slave)

    def state(self):
        import termios
        return sha256(repr(termios.tcgetattr(self.slave)).encode()).hexdigest()

    def resize(self, width, height):
        import fcntl
        import termios
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", height, width, 0, 0))

    def streams(self):
        return dict(stdin=self.slave, stdout=self.slave)

    def key(self, key):
        data = {"Down": b"\x1b[B", "Up": b"\x1b[A"}.get(key, key.encode())
        require(os.write(self.master, data) == len(data), "Lost PTY key")

    def drain(self):
        import select
        while select.select([self.master], [], [], 0)[0]:
            self.output += os.read(self.master, 65536)
            require(len(self.output) < 1_000_000, "Excessive terminal redraws")

    def screen(self):
        self.drain()
        if DRAW not in self.output:
            return [], []
        frame = self.output.rsplit(DRAW, 1)[1]
        rows = re.split(rb"\x1b\[\d+;1H", frame)
        return ([r.replace(b"\x1b[96m", b"").replace(b"\x1b[0m", b"").decode("ascii") for r in rows],
                [i for i, r in enumerate(rows) if r.startswith(b"\x1b[96m") and r.endswith(b"\x1b[0m")])

    def crash(self, proc):
        proc.kill()

    def restored(self, before):
        self.drain()
        return self.output.startswith(ENTER) and self.output.endswith(LEAVE) and self.state() == before


class Console:
    """Only instantiated by the --private-console controller in orbit_terminal.py."""
    def __init__(self, members):
        import msvcrt
        self.members = members
        self.alone = {os.getpid()}
        require(self.members() == self.alone, "Expected a new private console")
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.input = os.open("CONIN$", os.O_RDWR | os.O_BINARY)
        self.stdout = os.open("CONOUT$", os.O_RDWR | os.O_BINARY)
        self.handle = ctypes.c_void_p(msvcrt.get_osfhandle(self.input))

    def close(self):
        os.close(self.input)
        os.close(self.stdout)

    def streams(self):
        return dict(stdin=self.input, stdout=self.stdout)

    @contextmanager
    def active(self):
        import msvcrt
        fd = os.open("CONOUT$", os.O_RDWR | os.O_BINARY)
        try:
            yield ctypes.c_void_p(msvcrt.get_osfhandle(fd))
        finally:
            os.close(fd)

    def info(self, handle):
        info = (ctypes.c_short * 11)()
        require(self.kernel.GetConsoleScreenBufferInfo(handle, info), "Cannot inspect console")
        return list(info)

    def state(self):
        with self.active() as out:
            values = self.info(out)
            for handle in (self.handle, out):
                mode = ctypes.c_ulong()
                require(self.kernel.GetConsoleMode(handle, ctypes.byref(mode)), "Missing console mode")
                values.append(mode.value)
            return sha256(repr(values).encode()).hexdigest()

    def resize(self, width, height):
        with self.active() as out:
            width_now, height_now = self.info(out)[:2]
            if width > width_now or height > height_now:
                require(self.kernel.SetConsoleScreenBufferSize(out, max(width, width_now) | (max(height, height_now) << 16)),
                        "Cannot grow console buffer")
            rect = (ctypes.c_short * 4)(0, 0, width-1, height-1)
            if not self.kernel.SetConsoleWindowInfo(out, True, rect):
                raise OSError(ctypes.get_last_error(), f"Cannot resize console to {width}x{height}")

    def key(self, key):
        data = b""
        for c in [key] if key in ("Down", "Up") else list(key):
            code, char = {"Down": (40, 0), "Up": (38, 0)}.get(c, (0, 0))
            if not code:
                code, char = ord(c.upper()), ord(c)
            for pressed in (1, 0):
                data += struct.pack("<H2xIHHHHI", 1, pressed, 1, code, 0, char, 0)
        n = ctypes.c_ulong()
        count = len(data) // 20
        require(self.kernel.WriteConsoleInputW(self.handle, data, count, ctypes.byref(n)) and n.value == count,
                "Lost private console key")

    def screen(self):
        with self.active() as out:
            x, y, right, bottom = self.info(out)[5:9]
            width, height = right-x+1, bottom-y+1
            require(0 < width <= 32767 and 0 < height <= 32767 and width*height <= 1048576,
                    "Unexpected private console bounds")
            # Orbit draws in one WriteConsoleOutputW call. Read one rectangle too.
            # Separate reads per line can mix both selections during a redraw.
            region = (ctypes.c_short * 4)(x, y, right, bottom)
            cells = (ctypes.c_uint32 * (width*height))()
            require(self.kernel.ReadConsoleOutputW(out, cells, width | (height << 16), 0, region)
                    and list(region) == [x, y, right, bottom], "Incomplete private console frame")
            rows, colors = [], []
            for i in range(height):
                # Windows CHAR_INFO contains a UTF-16 code unit followed by a WORD of attributes.
                row = cells[i*width:(i+1)*width]
                if row[0] >> 16 == 11:
                    colors.append(i)
                rows.append("".join(chr(c & 0xffff) for c in row).rstrip(" "))
            return rows, colors

    def crash(self, proc):
        # Terminate only the freshly launched application, leaving its EWZ parent to reap it.
        peers = self.members() - self.alone
        require(proc.pid in peers and len(peers) in (1, 2), "Unexpected console clients")
        target, = peers if len(peers) == 1 else peers - {proc.pid}
        self.kernel.OpenProcess.restype = ctypes.c_void_p
        handle = ctypes.c_void_p(self.kernel.OpenProcess(1, False, target))
        require(handle.value, "Missing application process")
        try:
            require(self.kernel.TerminateProcess(handle, 71), "Cannot stop private TUI")
        finally:
            self.kernel.CloseHandle(handle)

    def restored(self, before):
        return self.members() == self.alone and self.state() == before


def session(command, cwd, env, crash, members):
    device = Console(members) if os.name == "nt" else Pty()
    snapshots = []
    try:
        if os.name != "nt":
            device.resize(*WIDE)
        before = device.state()
        with sp.Popen(command, cwd=cwd, env=env, stderr=sp.PIPE, **device.streams()) as proc:
            try:
                def expect(marker, timeout=15):
                    def match():
                        if proc.poll() is not None:
                            raise ValueError(f"Exited {proc.returncode} before {marker}, {proc.stderr.read(256)!r}")
                        lines, colors = device.screen()
                        compact = marker in ("> R10  Recovery", "> R09  Compatibility")
                        footer = "j/k move  q quit" if compact else "Graphics need the desktop window"
                        if (lines and lines[-1] == footer and len(lines) == (SMALL if compact else WIDE)[1]
                                and any(marker in line for line in lines)):
                            return dict(lines=lines, colors=colors)
                    try:
                        frame = until(match, timeout)
                    except ValueError as exc:
                        raise ValueError(f"TUI expected {marker}, saw {device.screen()[0][:5]}") from exc
                    snapshots.append(frame)
                    if os.name == "nt":
                        print("Private console", marker, len(frame["lines"]), frame["colors"],
                              [line for line in frame["lines"] if line.startswith("> ")], flush=True)
                if os.name == "nt":
                    until(lambda: any("Orbit Lab" in line for line in device.screen()[0]))
                    device.resize(*WIDE)
                expect("> B01")
                if crash:
                    device.crash(proc)
                else:
                    device.key("Down")
                    expect("> B02")
                    device.key("Up")
                    expect("> B01")
                    device.key("G")
                    expect("> R10")
                    device.resize(*SMALL)
                    expect("> R10  Recovery")
                    device.key("k")
                    expect("> R09  Compatibility")
                    device.resize(*WIDE)
                    expect("> R09  pending")
                    device.key("g")
                    expect("> B01")
                    device.key("rc")
                    expect("Cancelled")
                    device.key("r")
                    expect("Done  ", 100)
                    device.key("e")
                    expect("Saved results-")
                    device.key("q")
                status = proc.wait(timeout=15)
                try:
                    until(lambda: device.restored(before))
                except ValueError as exc:
                    raise ValueError(f"Console restoration failed after exit {status}, crash={crash}") from exc
                errors = proc.stderr.read()
                require(not errors, f"Unexpected TUI error output {errors[:256]!r}")
            finally:
                if proc.poll() is None:
                    if os.name == "nt":
                        sp.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=10)
                    proc.kill()
        return dict(frames=snapshots, before=before, after=device.state(), exit=status,
                    transcript=device.output.hex() if os.name != "nt" else None)
    finally:
        device.close()


def exercise(command, cwd, members=None):
    cmd = command + ["--tui"]
    with tempfile.TemporaryDirectory(prefix="Orbit terminal ") as home:
        env = dict(os.environ, HOME=home, USERPROFILE=home, LOCALAPPDATA=home, XDG_DATA_HOME=home, TERM="xterm")
        env.pop("NO_COLOR", None)
        plain = sp.run(cmd, input=b"", capture_output=True, env=env, cwd=cwd, check=True, timeout=15)
        require(not plain.stderr, "Redirected catalog wrote diagnostics")
        normal = session(cmd, cwd, env, False, members)
        crash = session(cmd, cwd, dict(env, NO_COLOR="1"), True, members)
        report, = (Path(home)/"Orbit Lab").glob("results-*.json")
        result = dict(redirect=plain.stdout.hex(), normal=normal, crash=crash, export=read_report(report))
        verify(result, os.name == "nt")
        return result


def verify(data, windows):
    captions = {"S01": "Save and reload", "S02": "Save boundaries"}
    listing = [case + "  " + captions.get(case, row[1]) for case, row in catalog().items()]
    newline = "\r\n" if windows else "\n"
    require(data["redirect"] == ((newline.join(listing) + newline).encode().hex()),
            "Redirected catalog or line endings changed")
    export = data["export"]
    rows = export["cases"]
    require(export["language"] == "C++" and export["seed"] == 42 and not export["running"]
            and export["selection"] == "" and [r["id"] for r in rows] == IDS
            and all(r["status"] in ("pass", "pending", "blocked") for r in rows), "Bad TUI export")
    statuses = {row["id"]: row["status"] for row in rows}
    require(all(statuses[k] == "pass" for k in ("S06", "P01", "P02", "N07", "N09", "L01"))
            and statuses["P06"] == "pending" and statuses["G07"] != "pass", "Wrong terminal check scope")
    parallel = export["parallel"]
    require(parallel["workers"] == min(parallel["logical_cpus"], 8) and parallel["batches"] == 32
            and 0 < parallel["peak_tasks"] <= parallel["workers"], "Missing TUI worker results")
    passed = sum(s == "pass" for s in statuses.values())
    for name in ("normal", "crash"):
        item = data[name]
        crashed = name == "crash"
        require(item["before"] == item["after"] and re.fullmatch("[a-f0-9]{64}", item["before"])
                and type(item["exit"]) is int and item["exit"] == ((71 if windows else -9) if crashed else 0),
                "Terminal settings or exit status changed")
        order = ["B01"] if crashed else ["B01", "B02", "B01", "R10", "R10", "R09", "R09", "B01", "B01", "B01", "B01"]
        require(len(item["frames"]) == len(order), "Missing TUI frame")
        raw = None if windows else bytes.fromhex(item["transcript"])
        if windows:
            require(item["transcript"] is None, "Unexpected PTY stream on Windows")
        else:
            require(raw.startswith(ENTER + DRAW) and raw.endswith(LEAVE) and
                    (not crashed or b"\x1b[96m" not in raw), "Missing PTY restoration or NO_COLOR ignored")
        for i, (frame, case) in enumerate(zip(item["frames"], order)):
            lines = frame["lines"]
            compact = i in (4, 5)
            width, height = SMALL if compact else WIDE
            require(len(lines) == height and all(len(line) < width and line.isascii() and line.isprintable()
                    for line in lines), "Bad terminal frame bounds")
            selected = [j for j, line in enumerate(lines) if line.startswith("> ")]
            require(len(selected) == 1 and lines[selected[0]].startswith("> " + case + "  "),
                    f"Navigation failed at {name} frame {i}, expected {case}, got {[lines[j] for j in selected]}")
            require(frame["colors"] == ([] if crashed else sorted({0, selected[0]})), "Incorrect terminal colors")
            if compact:
                require(lines[0] == ("> " + listing[IDS.index(case)])[:width-1]
                        and lines[-1] == "j/k move  q quit", "Compact display mismatch")
            else:
                require(lines[0].startswith(f"Orbit Lab   {IDS.index(case)+1}/83   ")
                        and lines[-1] == "Graphics need the desktop window", "Wrong catalog position")
            if not windows:
                encoded = [line.encode() for line in lines]
                for index in frame["colors"]:
                    encoded[index] = b"\x1b[96m" + encoded[index] + b"\x1b[0m"
                image = DRAW + b"".join((f"\x1b[{j+1};1H".encode() if j else b"") + line
                                        for j, line in enumerate(encoded))
                require(image in raw, "TUI frame missing from PTY stream")
                raw = raw.split(image, 1)[1]
        if not crashed:
            headers = [f["lines"][0] for f in item["frames"]]
            require(headers[8].endswith("Cancelled") and
                    headers[9].endswith(f"Done  {passed} pass  0 fail  {len(IDS)-passed} open")
                    and re.search(r"Saved results-\d+\.json$", headers[10]), "Run, cancel or export failed")
    return dict(cases=len(rows), passed=passed, frames=12, restored=2)


def replay(path, binary, package, runner):
    report = read_report(path)
    require(report["binary"] == binary and report["package"] == package and report["runner"] == runner,
            "TUI evidence has different inputs")
    require(set(report["trials"]) == {"native", "ewz"}, "Missing TUI launch")
    results = [verify(report["trials"][name], binary["target"].startswith("windows-"))
               for name in ("native", "ewz")]
    require(results[0] == results[1] and report["trials"]["native"]["export"]["cases"]
            and [r["status"] for r in report["trials"]["native"]["export"]["cases"]] ==
                [r["status"] for r in report["trials"]["ewz"]["export"]["cases"]], "TUI launches disagree")
    return results[0]
