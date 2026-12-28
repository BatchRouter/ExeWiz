"""Exercise the real Orbit Lab desktop window in a fresh private X server.

Run with a desktop binary and a new evidence directory. Requires Xvfb, xauth,
xdotool, Mesa software OpenGL and Python Pillow with XCB support. All input is
sent on the disposable display. The app only sees a temporary home directory.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess as sp
import sys
import tempfile
import time
import zlib

from orbit import check_catalog, require
from qualify_orbit import IDS, unique


def record(value):
    first = struct.pack(">BH", 2, value)
    return first + struct.pack(">I", zlib.crc32(first))


def until(probe, reason, seconds=8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = probe()
        if result:
            return result
        time.sleep(.045)
    raise RuntimeError(reason)


class Window:
    def __init__(self, process):
        self.process = process
        def find():
            require(process.poll() is None, "Application exited before opening a window")
            return sp.run(["xdotool", "search", "--onlyvisible", "--pid", str(process.pid)],
                          text=True, capture_output=True, timeout=3).stdout.split()
        ids = until(find, "No visible application window", 20)
        require(len(ids) == 1, "Ambiguous application window")
        self.id = ids[0]
        self.focus()
        geo = dict(line.split("=", 1) for line in self.x("getwindowgeometry", "--shell", self.id).splitlines())
        self.left, self.top = int(geo["X"]), int(geo["Y"])
        require((geo["WIDTH"], geo["HEIGHT"]) == ("1120", "760"), "Unexpected initial window size")
        until(lambda: self.frame().getpixel((32, 550)) == (26, 32, 55), "Dashboard did not draw", 20)

    def x(self, *args):
        return sp.check_output(["xdotool", *args], text=True, timeout=5).strip()

    def focus(self):
        self.x("windowfocus", "--sync", self.id)
        self.x("mousemove", "--window", self.id, "20", "20")
        require(self.x("getwindowfocus") == self.id, "Window did not receive focus")

    def frame(self):
        from PIL import ImageGrab
        require(self.process.poll() is None, "Application exited during input")
        return ImageGrab.grab(bbox=(self.left, self.top, self.left+1120, self.top+760),
                              xdisplay=os.environ["DISPLAY"]).convert("RGB")

    def input(self, action):
        require(self.x("getwindowfocus") == self.id, "Input focus moved")
        if isinstance(action, tuple):
            # Keep the pointer over the button until the program has polled
            # input. A complete 120 ms click can fall between software frames.
            point = (action[0], action[1] - 16)
            base = (152, 208, 255) if action == (988, 45) else (51, 61, 97)
            self.x("mousemove", "--window", self.id, *map(str, action))
            until(lambda: self.frame().getpixel(point) != base, "Button did not show hover")
            require(self.x("getwindowfocus") == self.id, "Input focus moved before click")
            self.x("mousedown", "1")
            try:
                # The first swap might already be in progress at mouse-down.
                # Observe two new renderings without sending any further input.
                def scene():
                    return self.frame().crop((180, 130, 530, 380)).tobytes()
                for _ in range(2):
                    before = scene()
                    until(lambda: scene() != before, "Scene stalled during click")
            finally:
                self.x("mouseup", "1", "mousemove", "--window", self.id, "20", "20")
            until(lambda: self.frame().getpixel(point) == base, "Button stayed highlighted")
        else:
            self.x("keydown", action)
            time.sleep(.12)
            self.x("keyup", action)


def value_image(image):
    return image.crop((838, 99, 1086, 141)).tobytes()


def has_focus(image, index):
    # Check the actual focus ring instead of assuming Tab changed the selection.
    return image.getpixel((753 + 115*index, 148)) == (255, 209, 111)


def exercise(binary, out):
    home = Path(os.environ["HOME"])
    profile = Path(os.environ["XDG_DATA_HOME"]) / "orbit-lab"
    path = profile / "tally.sav"
    trace = []
    report = dict(binary_sha256=sha256(binary.read_bytes()).hexdigest(), driver="Xvfb / llvmpipe",
                  owner="external desktop interaction", status="fail", steps=trace)
    values = {}
    add, undo, reset = (791, 174), (906, 174), (1021, 174)
    start, export = (988, 45), (807, 45)

    @contextmanager
    def launch(label):
        with (out / (label + ".log")).open("wb") as stream, sp.Popen(
                [str(binary)], cwd=home, stdout=stream, stderr=sp.STDOUT, stdin=sp.DEVNULL) as proc:
            try:
                win = Window(proc)
                yield win
                win.input("Escape")
                require(proc.wait(timeout=10) == 0, "Application did not close normally")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)

    def check(win, label, action, count, focus=None, persisted=True):
        step = dict(name=label, input=action, expected_count=count, focus=focus)
        trace.append(step)
        before = time.monotonic()
        if action is not None:
            win.input(action)
        def ready():
            frame = win.frame()
            if focus is not None and not has_focus(frame, focus):
                return None
            if persisted and (not path.exists() or path.read_bytes() != record(count)):
                return None
            pixels = value_image(frame)
            if count in values and values[count] != pixels:
                return None
            if count not in values and pixels in values.values():
                return None
            return frame
        frame = until(ready, f"{label} did not reach expected visible tally, focus and save")
        values[count] = value_image(frame)
        frame.save(out / (label + ".png"))
        step.update(elapsed_ms=round((time.monotonic()-before)*1000, 2),
                    tally_pixels_sha256=sha256(values[count]).hexdigest(),
                    save_hex=path.read_bytes().hex() if path.exists() else None)

    def exported(win, label, running=False):
        folder = home / "Orbit Lab"
        before = set(folder.glob("results-*.json"))
        win.input(export)
        def new_file():
            files = set(folder.glob("results-*.json")) - before
            require(len(files) <= 1, "Multiple exports from one input")
            if files:
                data = files.pop().read_bytes()
                if data.endswith(b"\n"):
                    return data
        content = until(new_file, "Export did not create a complete report")
        output = out / (label + ".json")
        output.write_bytes(content)
        data = json.loads(content, object_pairs_hook=unique)
        require(data["running"] is running and [r["id"] for r in data["cases"]] == IDS,
                f"Invalid case order or running state for {label}")
        return data["cases"]

    try:
        with launch("first") as win:
            check(win, "initial", None, 0, persisted=False)
            check(win, "tab-add", "Tab", 0, 0, False)
            check(win, "enter-add", "Return", 1, 0)
            check(win, "click-add", add, 2, 0)
            check(win, "click-undo", undo, 1, 1)
            check(win, "click-reset", reset, 0, 2)
            check(win, "key-add", "Right", 1, 0)
            check(win, "key-undo", "Left", 0, 1)
            check(win, "second-add", "Right", 1, 0)
            check(win, "key-reset", "r", 0, 2)
            check(win, "reverse-tab", "shift+Tab", 0, 1)
            check(win, "forward-tab", "Tab", 0, 2)
            check(win, "prepare-reopen", add, 1, 0)
            with launch("second") as other:
                check(other, "isolated-zero", None, 0, persisted=False)
                check(other, "isolated-one", add, 1, 0, False)
                check(other, "isolated-two", "Right", 2, 0, False)
                require(path.read_bytes() == record(1), "Second window overwrote the first profile")
            win.focus()
            check(win, "focus-restored", None, 1, 0)
        with launch("reopen") as win:
            check(win, "reopened", None, 1)
            check(win, "tab-again", "Tab", 1, 0)
            check(win, "space-add", "space", 2, 0)
            require((profile / "tally.previous").read_bytes() == record(1), "Wrong backup")
            # Compare the label, ignoring the hover color and focus border. A cancelled
            # worker may still be closing its sockets when the first frame is drawn.
            def button_text():
                return win.frame().crop((916, 34, 1070, 57)).convert("L").point(
                    lambda shade: 255 if shade < 64 else 0).tobytes()
            idle = button_text()
            win.input(start)
            until(lambda: button_text() != idle, "Run button did not switch to Cancel")
            win.input("c")
            until(lambda: button_text() == idle, "Workers did not finish cancelling")
            rows = exported(win, "cancelled")
            require(any(r["status"] == "cancelled" for r in rows) and
                    not any(r["status"] == "fail" for r in rows), "Cancel did not stop the run")
            win.frame().save(out / "cancelled.png")
            win.input("t")
            check(win, "during-run", "Left", 1, 1)
            time.sleep(.8)
            pending = exported(win, "in-progress", running=True)
            require(next(r for r in pending if r["id"] == "G04")["status"] == "pending",
                    "Frame trial was recorded before a full animation cycle")
            def completed():
                log = (out / "reopen.log").read_bytes()
                return b"C++ native |" in log
            until(completed, "No completed trial after rerun", 30)
            until(lambda: button_text() == idle, "Rerun remained busy")
            rows = exported(win, "restarted")
            states = check_catalog(out / "restarted.json")
            require(all(states[i] == "pass" for i in ("G01", "G02", "G03", "G04", "G06")),
                    "Fresh trial missing after cancel")
            win.frame().save(out / "restarted.png")
        damaged = record(1)[:-1] + bytes([record(1)[-1] ^ 1])
        path.write_bytes(damaged)
        with launch("bad-save") as win:
            check(win, "bad-save-start", None, 0, persisted=False)
            check(win, "bad-save-change", add, 1, 0, False)
            require(path.read_bytes() == damaged, "Damaged profile was overwritten")
        report.update(status="pass", checks=["U01 pointer, keyboard, focus and reopen",
                      "second window isolation", "cancellation, export and restart",
                      "damaged save preservation"], release_review="physical interaction still required")
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        (out / "interaction.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    binary, out = args.binary.resolve(strict=True), args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="orbit-ui-") as work:
        home = str(Path(work) / "Orbit home 雪")
        Path(home).mkdir(mode=0o700)
        env = os.environ.copy()
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
            env.pop(key, None)
        env.update(HOME=home, XDG_DATA_HOME=home+"/data", XDG_CONFIG_HOME=home+"/config",
                   XDG_CACHE_HOME=home+"/cache", XDG_RUNTIME_DIR=home, TMPDIR=work,
                   LIBGL_ALWAYS_SOFTWARE="1")
        sp.run(["xvfb-run", "-a", "-s", "-screen 0 1280x920x24 -noreset -nolisten tcp",
                sys.executable, "-B", "-c",
                "import sys; from pathlib import Path; from orbit_interaction import exercise; "
                "exercise(Path(sys.argv[1]),Path(sys.argv[2]))", binary, out],
               cwd=Path(__file__).resolve().parent, env=env, check=True)


if __name__ == "__main__":
    main()
