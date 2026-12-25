"""Check Orbit Lab input on a disposable hosted Windows runner.

Only the test's own application window receives messages. This exercises the
Windows event handlers, focus order and saved files. A physical mouse, keyboard
and assistive technology still require separate device review.
"""
import argparse
import ctypes
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time

from orbit import require
from orbit_build_checks import digest
from orbit_interaction import record, until


class Window:
    def __init__(self, process):
        self.process = process
        self.api = ctypes.WinDLL("user32", use_last_error=True)
        self.api.FindWindowExW.argtypes = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR]
        self.api.FindWindowExW.restype = wt.HWND
        self.api.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
        self.api.IsWindowVisible.argtypes = [wt.HWND]
        self.api.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
        self.api.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        self.api.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
        self.api.MapVirtualKeyW.restype = wt.UINT

        def find():
            require(process.poll() is None, "Application exited before opening a window")
            window = None
            while True:
                window = self.api.FindWindowExW(None, window, None, "Orbit Lab - C++")
                if not window:
                    return None
                if self.owned(window) and self.api.IsWindowVisible(window):
                    return window
        self.window = until(find, "No Orbit Lab window in this process", 25)

    def owned(self, window):
        pid = wt.DWORD()
        self.api.GetWindowThreadProcessId(window, ctypes.byref(pid))
        return self.process.poll() is None and pid.value == self.process.pid

    def post(self, message, value, detail):
        require(self.owned(self.window), "Orbit Lab closed")
        require(self.api.PostMessageW(self.window, message, value, detail), "Message rejected")

    def key(self, code):
        scan = self.api.MapVirtualKeyW(code, 0)
        require(0 < scan <= 255, "Missing key mapping")
        detail = 1 | (scan << 16)
        if code in (0x25, 0x27):
            detail |= 1 << 24
        self.post(0x100, code, detail)
        if code == 0x1b:
            # Escape closes the window on keydown. The caller verifies the exit code.
            return
        time.sleep(.20)
        self.post(0x101, code, detail | 0xc0000000)
        time.sleep(.15)

    def click_tally(self, index):
        # The panel is anchored to the right. Small displays can clamp the initial size.
        rect = wt.RECT()
        require(self.owned(self.window) and self.api.GetClientRect(self.window, ctypes.byref(rect)),
                "Cannot measure Orbit Lab client area")
        x, y = rect.right - 329 + index * 115, 174
        require(0 < x < rect.right and y < rect.bottom, "Tally button outside client area")
        print(f"Client {rect.right} x {rect.bottom}, button {index} at {x},{y}", flush=True)
        point = x | (y << 16)
        self.post(0x200, 0, point)
        self.post(0x201, 1, point)
        time.sleep(.20)
        self.post(0x202, 0, point)
        time.sleep(.15)


def run(binary, out, work, trace):
    home = work / "Orbit profile 雪"
    app = work / "app"
    home.mkdir()
    shutil.copytree(binary.parent, app)
    shutil.copyfile(os.environ["ORBIT_TEST_MESA"], app / "opengl32.dll")
    executable = app / binary.name
    require(digest(executable) == digest(binary), "Application copy changed")
    env = dict(os.environ, USERPROFILE=str(home), LOCALAPPDATA=str(home / "local"),
               APPDATA=str(home / "roaming"), HOME=str(home))
    save = home / "local/Orbit Lab/tally.sav"

    def check(action, count):
        until(lambda: save.is_file() and save.read_bytes() == record(count),
              f"{action} did not save {count}")
        trace.append(dict(action=action, expected=count, actual_hex=save.read_bytes().hex()))

    for label in ("controls", "reopen"):
        with (out / (label + ".log")).open("wb") as stream, sp.Popen(
                [str(executable), "--watch"], cwd=work, env=env, stdin=sp.DEVNULL,
                stdout=stream, stderr=sp.STDOUT) as proc:
            try:
                win = Window(proc)
                # The first valid export proves the event loop is accepting input.
                folder = home / "Orbit Lab"
                prior = set(folder.glob("results-*.json"))
                until(lambda: b"C++ native |" in (out / (label + ".log")).read_bytes(),
                      "Renderer did not finish its trial", 40)
                time.sleep(.65)
                win.key(ord('E'))
                until(lambda: set(folder.glob("results-*.json")) - prior, "No export from window", 15)
                if label == "controls":
                    win.click_tally(0)
                    check("click Add", 1)
                    win.key(0x0d)
                    check("Enter on Add", 2)
                    win.key(0x09)
                    win.key(0x20)
                    check("Tab, Space on Undo", 1)
                    win.click_tally(2)
                    check("click Reset", 0)
                    win.key(0x27)
                    check("Right", 1)
                    win.click_tally(1)
                    check("click Undo", 0)
                    win.key(0x27)
                    check("Right again", 1)
                    win.key(ord('R'))
                    check("R", 0)
                    win.key(0x27)
                    check("prepare reopen", 1)
                else:
                    # An app that forgot the saved value would write 1 here.
                    win.key(0x27)
                    check("Right after reopen", 2)
                    win.key(0x25)
                    check("Left", 1)
                win.key(0x1b)
                require(proc.wait(timeout=15) == 0, "Application did not close normally")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    require(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true",
            "Use the Windows comparison job on a disposable runner")
    binary, out = args.binary.resolve(strict=True), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = dict(binary_sha256=digest(binary), steps=[], status="fail",
                  owner="external Windows window messages", physical_input=False)
    try:
        with tempfile.TemporaryDirectory(prefix="Orbit controls ") as folder:
            run(binary, out, Path(folder), report["steps"])
        report["status"] = "pass"
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        (out / "interaction.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
