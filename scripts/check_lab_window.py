"""Compare the eight Tally windows on a private Xvfb display (Linux)."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import ImageGrab


def x(*args):
    return subprocess.check_output(["xdotool", *args], text=True, timeout=5).strip()


def picture():
    # The private display has no window manager or frame decorations.
    time.sleep(0.65)
    pixels = ImageGrab.grab(bbox=(0, 0, 430, 340), xdisplay=os.environ["DISPLAY"])
    return hashlib.sha256(pixels.tobytes()).hexdigest()


def exercise(binary, sample):
    with subprocess.Popen([binary, "lab", "open", sample]) as proc:
        try:
            deadline = time.monotonic() + 600
            while proc.poll() is None and time.monotonic() < deadline:
                try:
                    window = x("search", "--onlyvisible", "--name", "^Tally$")
                    break
                except subprocess.CalledProcessError:
                    time.sleep(0.1)
            else:
                raise RuntimeError(f"No Tally window for {sample.name}")
            time.sleep(0.8)
            x("windowfocus", window)
            x("mousemove", "700", "600")
            zero = picture()
            x("key", "Right")
            one = picture()
            x("key", "Left")
            if zero == one or picture() != zero:
                raise RuntimeError(f"Add or Undo failed for {sample.name}")
            x("key", "Right")
            time.sleep(0.4)
            x("key", "r")
            if picture() != zero:
                raise RuntimeError(f"Reset failed for {sample.name}")
            x("key", "Escape")
            if proc.wait(timeout=10) != 0:
                raise RuntimeError(f"Abnormal exit for {sample.name}")
            print(sample.name, zero[:12], one[:12], flush=True)
            return zero, one
        finally:
            if proc.poll() is None:
                proc.kill()


def check(binary):
    with tempfile.TemporaryDirectory() as work:
        os.environ["EXEWIZ_HOME"] = str(Path(work) / "profile")
        samples = Path(work) / "samples"
        subprocess.run([binary, "lab", "pack", samples], check=True, timeout=30)
        results = [exercise(binary, p) for p in sorted(samples.glob("*.ewz"))]
        if len(results) != 8 or len(set(results)) != 1:
            raise RuntimeError(f"Expected eight matching pairs of images, got {results}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    args = parser.parse_args()
    # Only the subprocess inside xvfb-run invokes xdotool.
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET"):
        env.pop(key, None)
    subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1024x768x24 -noreset -nolisten tcp",
                    sys.executable, "-c",
                    "from check_lab_window import check; import sys; check(sys.argv[1])",
                    args.ewiz.resolve(strict=True)],
                   cwd=Path(__file__).resolve().parent, env=env, check=True)
