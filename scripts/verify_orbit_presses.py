"""Deliver complete clicks between two frames on a disposable Linux display.

The driver pauses only its own child. Input goes to Xvfb with an isolated home.
This checks ordering and lost presses. It does not measure presentation latency.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import tempfile

from orbit_interaction import Window, record, require, until, value_image


def burst(win, clicks):
    process = win.process
    require(process.poll() is None and win.x("getwindowfocus") == win.id, "Input target changed")
    process.send_signal(signal.SIGSTOP)
    try:
        until(lambda: os.waitpid(process.pid, os.WUNTRACED | os.WNOHANG)[0] == process.pid,
              "Window process did not stop")
        for index in clicks:
            win.x("mousemove", "--window", win.id, str(791 + 115*index), "174",
                  "mousedown", "1", "mouseup", "1")
        win.x("mousemove", "--window", win.id, "20", "20")
    finally:
        process.send_signal(signal.SIGCONT)


def exercise(binary, out):
    home = Path(os.environ["HOME"])
    path = Path(os.environ["XDG_DATA_HOME"]) / "orbit-lab/tally.sav"
    path.parent.mkdir(mode=0o700, parents=True)
    path.write_bytes(record(0))
    steps = []
    data = dict(binary_sha256=sha256(binary.read_bytes()).hexdigest(), steps=steps, status="fail")
    with (out / "events.log").open("wb") as stream, sp.Popen(
            [binary], cwd=home, stdout=stream, stderr=sp.STDOUT, stdin=sp.DEVNULL) as child:
        try:
            win = Window(child)
            # Keyboard controls give the expected visible glyphs independently.
            samples = [value_image(win.frame())]
            for count, key in [(1, "Right"), (2, "Right"), (0, "r")]:
                win.input(key)
                until(lambda: path.read_bytes() == record(count), "Missing control save")
                if count:
                    pixels = until(lambda: (v if (v := value_image(win.frame())) not in samples else None),
                                   "Missing control tally")
                    samples.append(pixels)
                else:
                    until(lambda: value_image(win.frame()) == samples[0], "Tally did not reset")
            previous = path.parent / "tally.previous"
            for label, clicks, expected, backup in (("single", [0], 1, 0), ("double", [0, 0, 1], 2, 3),
                                                     ("ordered", [0, 2, 0], 1, 0), ("undo", [1], 0, 1)):
                burst(win, clicks)
                def complete():
                    image = win.frame()
                    if (path.read_bytes() == record(expected) and previous.read_bytes() == record(backup)
                            and value_image(image) == samples[expected]):
                        return image
                frame = until(complete, f"{label} missed or reordered a press", 12)
                frame.save(out / (label + ".png"))
                steps.append(dict(name=label, buttons=clicks, expected=expected,
                                  saved=path.read_bytes().hex(), previous=previous.read_bytes().hex(),
                                  pixels=sha256(value_image(frame)).hexdigest()))
            win.input("Escape")
            require(child.wait(timeout=10) == 0 and path.read_bytes() == record(0), "Unexpected final tally")
            data["status"] = "pass"
        except Exception as error:
            data["error"] = str(error)
            raise
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
            (out / "presses.json").write_text(json.dumps(data, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    require(sys.platform == "linux", "Requires Linux and Xvfb")
    binary, out = args.binary.resolve(strict=True), args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="orbit-presses-") as work:
        env = os.environ.copy()
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
            env.pop(key, None)
        env.update(HOME=work, XDG_DATA_HOME=work+"/data", XDG_CONFIG_HOME=work+"/config",
                   XDG_CACHE_HOME=work+"/cache", XDG_RUNTIME_DIR=work, TMPDIR=work,
                   LIBGL_ALWAYS_SOFTWARE="1")
        sp.run(["xvfb-run", "-a", "-s", "-screen 0 1280x920x24 -noreset -nolisten tcp",
                sys.executable, "-B", "-c",
                "import sys; from pathlib import Path; from verify_orbit_presses import exercise; "
                "exercise(Path(sys.argv[1]),Path(sys.argv[2]))", binary, out],
               cwd=Path(__file__).resolve().parent, env=env, check=True)


if __name__ == "__main__":
    main()
