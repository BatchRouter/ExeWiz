"""Test real tally save failures inside a private, bounded Linux tmpfs.

Use an unprivileged account with user and mount namespaces, Xvfb, xdotool and
Pillow. Only the data directory lives on the test volume. The app and display
server run with the original numeric user ID and no effective capabilities.
"""
import argparse
from contextlib import contextmanager
import errno
from hashlib import sha256
import json
import os
import signal
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from orbit_build_checks import digest
from orbit_interaction import Window, record, require, until, value_image

LIMIT = 512 * 1024
MOUNT = """
set -eu
test "$(readlink /proc/self/ns/mnt)" != "$1"
volume=$2
uid=$3
gid=$4
shift 4
mount -t tmpfs -o size=512k,nr_inodes=48,nosuid,nodev,noexec,mode=700 tmpfs "$volume"
trap 'umount "$volume"' EXIT
unshare --user --map-user="$uid" --map-group="$gid" -- "$@"
"""


def capacity(folder):
    info = os.statvfs(folder)
    return dict(total=info.f_blocks * info.f_frsize, free=info.f_bavail * info.f_frsize,
                page=info.f_frsize, inodes=info.f_files, available=info.f_favail)


def exhaust(folder, mode):
    before = capacity(folder)
    require(before["total"] == LIMIT and before["inodes"] == 48, "Unexpected volume limits")
    if mode == "inodes":
        for index in range(before["available"]):
            (folder / str(index)).touch(exist_ok=False)
    else:
        reserve = before["page"] if mode == "primary" else 0
        with (folder / "fill").open("xb", buffering=0) as stream:
            amount = before["free"] - reserve
            require(0 < amount <= LIMIT and stream.write(bytes(amount)) == amount, "Short filler write")
    filled = capacity(folder)
    if mode == "inodes":
        require(filled["available"] == 0 and filled["free"] > 0, "Inode limit not reached")
    else:
        require(filled["available"] > 0 and filled["free"] == reserve, "Block limit not reached")
    return filled


def verify_full(folder):
    try:
        with (folder / "probe").open("xb", buffering=0) as stream:
            stream.write(b"x")
    except OSError as error:
        require(error.errno == errno.ENOSPC, f"Unexpected storage error {error}")
        return error.errno
    raise RuntimeError("The kernel accepted another write")


def exercise(binary, out, uid, outer):
    volume = Path(os.environ["XDG_DATA_HOME"])
    namespace = os.readlink("/proc/self/ns/mnt")
    require(namespace != outer and os.geteuid() == uid != 0, "Wrong mount namespace or user")
    caps = next(line for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("CapEff:"))
    require(int(caps.split()[1], 16) == 0, "Unexpected privileges")
    fs = sp.check_output(["findmnt", "-n", "-o", "FSTYPE", "--mountpoint", volume], text=True).strip()
    require(fs == "tmpfs" and volume.is_mount() and not list(volume.iterdir()), "Expected an empty tmpfs")
    profile = volume / "orbit-lab"
    profile.mkdir(mode=0o700)
    save, previous = profile / "tally.sav", profile / "tally.previous"
    samples = {}
    report = dict(binary_sha256=digest(binary), filesystem=fs, uid=uid,
                  namespace=namespace, outer=outer, caps=caps, status="fail", cases={})

    @contextmanager
    def launch(label):
        with (out / (label + ".log")).open("wb") as stream, sp.Popen(
                [str(binary)], cwd=os.environ["HOME"], stdout=stream, stderr=sp.STDOUT, stdin=sp.DEVNULL) as proc:
            try:
                win = Window(proc)
                yield win
                win.input("Escape")
                require(proc.wait(timeout=15) == 0, "Application exited abnormally")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=8)

    def verify(win, label, visible, stored, backup, warning=False):
        def match():
            frame = win.frame()
            marker = (255, 209, 111) in frame.crop((739, 126, 834, 144)).getdata()
            pixels = value_image(frame)
            if marker != warning or pixels != samples.get(visible, pixels):
                return None
            if visible not in samples and pixels in samples.values():
                return None
            if save.read_bytes() != record(stored) or (previous.read_bytes() if previous.exists() else None) != backup:
                return None
            if (profile / "tally.pending").exists():
                return None
            return frame
        frame = until(match, f"Unexpected visible or stored state at {label}", 15)
        samples[visible] = value_image(frame)
        frame.save(out / (label + ".png"))
        (out / (label + ".sav")).write_bytes(save.read_bytes())
        if backup is not None:
            (out / (label + ".previous")).write_bytes(previous.read_bytes())
        return dict(visible=visible, warning=warning, pixels=sha256(samples[visible]).hexdigest())

    try:
        save.write_bytes(record(1))
        with launch("reference") as win:
            verify(win, "reference-one", 1, 1, None)
            win.input("Right")
            verify(win, "reference-two", 2, 2, record(1))
        for mode in ("backup", "primary", "inodes"):
            case = report["cases"][mode] = {}
            save.write_bytes(record(1))
            previous.unlink()
            if mode != "primary":
                previous.write_bytes(record(0))
            old = record(1 if mode == "primary" else 0)
            filler = volume / "reserved"
            filler.mkdir()
            with launch(mode) as win:
                verify(win, mode + "-start", 1, 1, None if mode == "primary" else old)
                case["before_write"] = exhaust(filler, mode)
                win.input("Right")
                case["failed"] = verify(win, mode + "-failed", 2, 1, old, True)
                case["after_write"] = capacity(volume)
                case["errno"] = verify_full(filler)
                for file in filler.iterdir():
                    file.unlink()
                filler.rmdir()
            with launch(mode + "-restart") as win:
                case["restored"] = verify(win, mode + "-restored", 1, 1, old)
                win.input("Right")
                case["retry"] = verify(win, mode + "-retry", 2, 2, record(1))
            with launch(mode + "-reopen") as win:
                case["reopened"] = verify(win, mode + "-reopened", 2, 2, record(1))
            require(set(profile.iterdir()) == {save, previous}, "Unexpected profile files")
            print(mode, "ENOSPC, retained 1, retry and reopen at 2", flush=True)
        report["status"] = "pass"
    finally:
        (out / "capacity.json").write_text(json.dumps(report, indent=2) + "\n")


def replay(binary, out):
    """Check all three exhaustion points from saved evidence without running a program."""
    from compare_orbit_hosts import check_image, read
    data = read(out / "capacity.json")
    require(data["binary_sha256"] == digest(binary) and data["status"] == "pass"
            and data["filesystem"] == "tmpfs" and data["namespace"] != data["outer"]
            and data["uid"] > 0 and int(data["caps"].split()[1], 16) == 0, "Invalid process or mount evidence")
    samples = {}
    for value, name in [(1, "one"), (2, "two")]:
        frame = check_image(out / f"reference-{name}.png")
        samples[value] = sha256(value_image(frame)).hexdigest()
        require((out / f"reference-{name}.sav").read_bytes() == record(value), "Invalid reference tally")
    require(samples[1] != samples[2], "Identical reference images")
    for mode in ("backup", "primary", "inodes"):
        case = data["cases"][mode]
        before, after = case["before_write"], case["after_write"]
        require(case["errno"] == errno.ENOSPC and all(v["total"] == LIMIT and v["inodes"] == 48
                and 0 < v["page"] < LIMIT for v in (before, after)), "Wrong storage limit")
        if mode == "inodes":
            require(before["available"] == after["available"] == 0 and before["free"] == after["free"] > 0,
                    "Expected inode exhaustion")
        else:
            require(before["free"] == (before["page"] if mode == "primary" else 0)
                    and after["free"] == 0 and min(before["available"], after["available"]) > 0,
                    "Wrong block exhaustion point")
        backup = int(mode == "primary")
        original = out / (mode + "-start.previous")
        require((out / (mode + "-start.sav")).read_bytes() == record(1)
                and (not original.exists() if mode == "primary" else original.read_bytes() == record(0)),
                "Wrong initial save or backup")
        log = (out / (mode + ".log")).read_text(errors="replace")
        failure = "Create staging file" if mode == "inodes" else "Failed to flush staging file"
        require("Session-only tally: " + failure in log, "Missing save diagnostic")
        for stage, visible, stored, old in [("failed", 2, 1, backup), ("restored", 1, 1, backup),
                                            ("retry", 2, 2, 1), ("reopened", 2, 2, 1)]:
            label = mode + "-" + stage
            step = case[stage]
            frame = check_image(out / (label + ".png"))
            marker = (255, 209, 111) in frame.crop((739, 126, 834, 144)).getdata()
            require(frame.size == (1120, 760) and step["visible"] == visible
                    and step["warning"] is marker and marker == (stage == "failed")
                    and sha256(value_image(frame)).hexdigest() == step["pixels"] == samples[visible]
                    and (out / (label + ".sav")).read_bytes() == record(stored)
                    and (out / (label + ".previous")).read_bytes() == record(old),
                    f"Wrong screenshot or saved data at {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true", help="Only replay the recorded evidence")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    out = args.output.resolve()
    if args.verify:
        replay(binary, out)
        print("Verified storage limits, screenshots and saved bytes")
        return
    require(sys.platform == "linux" and os.geteuid() != 0, "Use a non-root Linux user")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="orbit-capacity-") as work:
        volume = Path(work) / "data"
        volume.mkdir(mode=0o700)
        outer = os.readlink("/proc/self/ns/mnt")
        uid = str(os.geteuid())
        env = os.environ.copy()
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
            env.pop(key, None)
        env.update(HOME=work, XDG_DATA_HOME=str(volume), XDG_CONFIG_HOME=work+"/config",
                   XDG_CACHE_HOME=work+"/cache", XDG_RUNTIME_DIR=work, TMPDIR=work,
                   LIBGL_ALWAYS_SOFTWARE="1", MESA_SHADER_CACHE_DISABLE="true")
        command = [
                "unshare", "--user", "--map-root-user", "--mount", "--propagation", "private",
                "bash", "-ec", MOUNT, "--", outer, volume, uid, str(os.getegid()),
                "xvfb-run", "-a", "-s", "-screen 0 1280x920x24 -noreset -nolisten tcp",
                sys.executable, "-B", "-c",
                "import sys; from pathlib import Path; from verify_tally_capacity import exercise; "
                "exercise(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4])",
                binary, out, uid, outer,
        ]
        with sp.Popen(command, cwd=Path(__file__).resolve().parent, env=env, start_new_session=True) as process:
            try:
                require(process.wait(timeout=300) == 0, "Storage trial did not complete")
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
        require(not list(volume.iterdir()), "Test volume leaked into the parent namespace")
    replay(binary, out)


if __name__ == "__main__":
    main()
