"""Observe only a window owned by the installed app in a disposable test profile."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

BASE = Path(__file__).resolve().parent


def linux_window(runtime):
    from Xlib import X, display, error, protocol

    conn = display.Display()
    try:
        pid_atom = conn.intern_atom("_NET_WM_PID")
        delete = conn.intern_atom("WM_DELETE_WINDOW")
        seen = {}
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            for win in conn.screen().root.query_tree().children:
                try:
                    owner = win.get_full_property(pid_atom, X.AnyPropertyType)
                    if not owner or win.get_attributes().map_state != X.IsViewable:
                        continue
                    process = Path(f"/proc/{int(owner.value[0])}/exe")
                    exe = process.resolve(strict=True)
                    if not exe.is_relative_to(runtime):
                        continue
                    size = win.get_geometry()
                    if size.width < 200 or size.height < 120:
                        continue
                    key = (win.id, exe)
                    if time.monotonic() - seen.setdefault(key, time.monotonic()) < 1:
                        continue
                    if delete not in win.get_wm_protocols():
                        raise RuntimeError("The app has no normal window close action")
                    msg = protocol.event.ClientMessage(
                        window=win, client_type=conn.intern_atom("WM_PROTOCOLS"),
                        data=(32, [delete, X.CurrentTime, 0, 0, 0]))
                    win.send_event(msg)
                    conn.sync()
                    for _ in range(100):
                        if not process.exists():
                            return [exe.name, size.width, size.height]
                        time.sleep(0.1)
                    raise RuntimeError("Closing the window did not stop its owner")
                except (error.BadWindow, FileNotFoundError, PermissionError):
                    continue
            time.sleep(0.2)
        raise RuntimeError("No visible app window on the private X server")
    finally:
        conn.close()


def observe(runtime):
    if sys.platform == "linux":
        return linux_window(runtime)
    if sys.platform == "darwin":
        command = ["swift", BASE / "desktop.swift", runtime]
    elif sys.platform == "win32":
        command = ["pwsh", "-NoProfile", "-NonInteractive", "-File", BASE / "desktop.ps1", runtime]
    else:
        raise RuntimeError("Unsupported window system")
    return json.loads(subprocess.check_output(command, timeout=100, encoding="utf-8"))


def launch_twice(ewiz, installed, work, env):
    runtime = (Path(env["EXEWIZ_HOME"]) / "runtime").resolve()
    measurements = []
    for attempt in ("first", "repeat"):
        # The detached GUI can inherit stdout and stderr. Pipes would wait for it to exit.
        with tempfile.TemporaryFile() as log:
            try:
                subprocess.run([ewiz, "run", installed], env=env, cwd=work, timeout=180,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=log, check=True)
                name, width, height = observe(runtime)
                if width < 200 or height < 120 or not name or Path(name).name != name:
                    raise RuntimeError("Invalid app window measurements")
                measurements.append({"launch": attempt, "executable": name,
                                     "width": width, "height": height})
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                log.seek(0)
                detail = log.read(2048).decode(errors="replace").strip()
                raise RuntimeError(f"{attempt} desktop launch failed: {exc} {detail}") from exc
    if measurements[0]["executable"] != measurements[1]["executable"]:
        raise RuntimeError("The executable changed on relaunch")
    return measurements
