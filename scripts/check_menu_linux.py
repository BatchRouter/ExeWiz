"""Exercise installed menu and file associations on an isolated Linux display."""

import csv
import hashlib
import json
import os
import subprocess as sp
import sys
import time
from pathlib import Path

from PIL import ImageGrab


def run(*args, check=True):
    return sp.run(
        args, stdin=sp.DEVNULL, capture_output=True, text=True, timeout=90, check=check
    ).stdout.strip()


def window(title):
    end = time.monotonic() + 35
    while time.monotonic() < end:
        found = run(
            "xdotool",
            "search",
            "--onlyvisible",
            "--name",
            "^" + title + "( |$)",
            check=False,
        )
        if found:
            return found.splitlines()[0]
        time.sleep(0.25)
    raise RuntimeError("No matching window for " + title)


def close_window(wid):
    from Xlib import X, display, protocol

    connection = display.Display()
    try:
        win = connection.create_resource_object("window", int(wid))
        delete = connection.intern_atom("WM_DELETE_WINDOW")
        if delete not in win.get_wm_protocols():
            raise RuntimeError("Window has no normal close action")
        msg = protocol.event.ClientMessage(
            window=win,
            client_type=connection.intern_atom("WM_PROTOCOLS"),
            data=(32, [delete, X.CurrentTime, 0, 0, 0]),
        )
        win.send_event(msg)
        connection.sync()
    finally:
        connection.close()
    for _ in range(50):
        if not run("xdotool", "getwindowname", wid, check=False):
            return
        time.sleep(0.1)
    raise RuntimeError("Window remained open")


def probe(package):
    name = package.name.removesuffix("-Setup.ewz")
    with Path("/results.tsv").open() as records:
        pins = {
            row["sha256"]: row
            for row in csv.DictReader(records, delimiter="\t")
            if row["repository"] == name
        }
    with package.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest not in pins:
        raise ValueError(f"{name} package digest")
    metadata = json.loads(run("ewiz", "inspect", package))
    record = pins[digest]
    if metadata["version"] != record["version"]:
        raise ValueError("Wrong installer version")
    app_id = metadata["id"]
    print(name, app_id, metadata["version"], flush=True)
    message = run("ewiz", "install", "--yes", package)
    if "Added to the application menu." not in message:
        raise RuntimeError(message)
    desktop = (
        Path.home()
        / ".local/share/applications"
        / f"com.batchrouter.ExeWiz.app.{app_id}.desktop"
    )
    run("desktop-file-validate", desktop)
    (installed,) = (Path.home() / ".local/share/ExeWiz/apps").glob("*.ewiz")
    if run("sha256sum", installed).split()[0] != digest:
        raise ValueError("Changed installed bytes")
    for mode, command in [
        ("menu", ["gio", "launch", desktop]),
        ("file", ["gio", "open", installed]),
    ]:
        sp.run(command, check=True, timeout=60)
        wid = window(name)
        time.sleep(1)
        pid = run("xdotool", "getwindowpid", wid)
        binary = (Path("/proc") / pid / "exe").resolve(strict=True)
        if not binary.is_relative_to(Path.home() / ".local/share/ExeWiz/runtime"):
            raise ValueError(
                f"{name} opened {binary.name} instead of the packaged program"
            )
        g = dict(
            row.split("=")
            for row in run("xdotool", "getwindowgeometry", "--shell", wid).splitlines()
        )
        x, y, w, h = [int(g[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")]
        image = ImageGrab.grab(
            bbox=(x, y, x + w, y + h), xdisplay=os.environ["DISPLAY"]
        )
        pixels = len(set(image.resize((160, 120)).getdata()))
        if w < 200 or h < 120 or pixels < 16:
            raise ValueError("Blank or tiny app window")
        print(mode, binary.name, w, h, pixels, flush=True)
        if binary.name != record["executable"]:
            raise ValueError("Unexpected desktop executable")
        close_window(wid)
        for _ in range(60):
            if not (Path("/proc") / pid / "exe").exists():
                break
            time.sleep(0.1)
        else:
            raise RuntimeError(name + " stayed running")
    run("ewiz", "remove", "--yes", app_id)
    if installed.exists() or desktop.exists():
        raise ValueError("Incomplete removal")
    print("PASS", name, flush=True)


if __name__ == "__main__":
    probe(Path(sys.argv[1]))
