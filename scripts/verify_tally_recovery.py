"""Interrupt real Orbit Lab saves on Linux, only on a private X display.

Usage: python3 scripts/verify_tally_recovery.py /path/to/orbit new-output-directory
Requires the same Xvfb, xdotool, Mesa and Pillow setup as orbit_interaction.py.
Run as an ordinary user. A per-process file limit tests short writes without
filling a disk. It cannot certify filesystem quotas or power-loss durability.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import tempfile

from orbit_interaction import Window, record, require, until, value_image


def exercise(binary, out):
    import resource
    home = Path(os.environ["HOME"])
    profile = Path(os.environ["XDG_DATA_HOME"]) / "orbit-lab"
    profile.mkdir(mode=0o700, parents=True, exist_ok=False)
    save = profile / "tally.sav"
    previous = profile / "tally.previous"
    legacy = bytes([1, 0, 1])
    save.write_bytes(legacy)
    samples = {}
    report = dict(binary_sha256=sha256(binary.read_bytes()).hexdigest(), status="fail", steps=[])

    @contextmanager
    def launch(kill_on_limit=False):
        # The file limit is applied to our child after startup. Log redirection to
        # a regular file could itself cause SIGXFSZ and invalidate the experiment.
        with sp.Popen([binary], stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL,
                      cwd=home, restore_signals=True) as process:
            try:
                win = Window(process)
                yield win
                if kill_on_limit:
                    result = process.wait(timeout=10)
                    require(result == -signal.SIGXFSZ, f"Unexpected writer exit {result}")
                    report["writer_signal"] = "SIGXFSZ"
                else:
                    win.input("Escape")
                    require(process.wait(timeout=10) == 0, "Application exited abnormally")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=10)

    def verify(win, label, count, stored, backup, unsaved=False):
        def ready():
            frame = win.frame()
            marker = (255, 209, 111) in frame.crop((739, 126, 834, 144)).getdata()
            pixels = value_image(frame)
            if marker != unsaved or samples.get(count, pixels) != pixels:
                return None
            if count not in samples and pixels in samples.values():
                return None
            if save.read_bytes() != record(stored) or previous.read_bytes() != backup:
                return None
            return frame
        frame = until(ready, f"Wrong visible or stored state at {label}", 15)
        samples[count] = value_image(frame)
        frame.save(out / (label + ".png"))
        report["steps"].append(dict(name=label, visible=count, unsaved=unsaved,
                                    pixels=sha256(samples[count]).hexdigest(),
                                    current=save.read_bytes().hex(), backup=backup.hex()))

    try:
        with launch() as win:
            verify(win, "migrated", 1, 1, legacy)
            stat = save.stat()
        with launch() as win:
            verify(win, "reopen", 1, 1, legacy)
            require(os.path.samestat(stat, save.stat()) and stat.st_mtime_ns == save.stat().st_mtime_ns,
                    "Reopening an unchanged save rewrote the migration")
            win.input("Right")
            verify(win, "saved", 2, 2, record(1))
            profile.chmod(0o500)
            try:
                win.input("Right")
                verify(win, "denied", 3, 2, record(1), True)
            finally:
                profile.chmod(0o700)
        with launch(kill_on_limit=True) as win:
            verify(win, "after-denial", 2, 2, record(1))
            resource.prlimit(win.process.pid, resource.RLIMIT_CORE, (0, 0))
            resource.prlimit(win.process.pid, resource.RLIMIT_FSIZE, (3, 3))
            win.input("Right")
        partial = profile / "tally.pending"
        require(partial.is_file() and partial.read_bytes() == record(2)[:3],
                "Did not interrupt a real partial backup write")
        report["interrupted_hex"] = partial.read_bytes().hex()
        require(save.read_bytes() == record(2) and previous.read_bytes() == record(1),
                "Partial backup displaced a valid save")
        with launch() as win:
            verify(win, "after-interrupt", 2, 2, record(1))
            require(not partial.exists(), "Restart left an abandoned staging file")
            win.input("Right")
            verify(win, "retry", 3, 3, record(2))
        with launch() as win:
            verify(win, "recovered", 3, 3, record(2))
        require(set(profile.iterdir()) == {save, previous}, "Unexpected file after recovery")
        report.update(status="pass", abandoned_staging_files=0)
    finally:
        (out / "tally-recovery.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    require(sys.platform == "linux" and os.geteuid() != 0, "Use a non-root Linux user")
    binary = args.binary.resolve(strict=True)
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="orbit-recovery-") as work:
        env = os.environ.copy()
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
            env.pop(key, None)
        env.update(HOME=work, XDG_DATA_HOME=work+"/data", XDG_CONFIG_HOME=work+"/config",
                   XDG_CACHE_HOME=work+"/cache", XDG_RUNTIME_DIR=work, TMPDIR=work,
                   LIBGL_ALWAYS_SOFTWARE="1", MESA_SHADER_CACHE_DISABLE="true")
        sp.run(["xvfb-run", "-a", "-s", "-screen 0 1280x920x24 -noreset -nolisten tcp",
                sys.executable, "-B", "-c",
                "import sys; from pathlib import Path; from verify_tally_recovery import exercise; "
                "exercise(Path(sys.argv[1]),Path(sys.argv[2]))", binary, out],
               cwd=Path(__file__).resolve().parent, env=env, check=True)


if __name__ == "__main__":
    main()
