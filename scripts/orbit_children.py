"""Check desktop file locking and drive the ordinary counter through pipes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
import re
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from orbit_build_checks import digest, require, write_json
from qualify_orbit import unique


# Independent fixed answers, including both boundaries and CRLF.
COUNTERS = (
    (0, b"undo\nadd\n", b"0\n1\n"),
    (999, b"add\nundo\n", b"999\n998\n"),
    (58, b"reset\r\nadd\n", b"0\n1\n"),
    (314, b"add\nadd\n", b"315\n316\n"),
)
INVALID = (
    (["--count", "41", "add", "unknown"], b"", b""),
    (["--count", "7", "--stream"], b"add\nunknown\n", b"7\n8\n"),
    (["--count", "7", "--stream"], b"undo", b"7\n"),
    (["--count", "7", "--stream"], b"reset\0\n", b"7\n"),
    (["--count", "7", "--stream"], b"a" * 64 + b"\n", b"7\n"),
    (["--count", "7", "--stream"], b"\n", b"7\n"),
)


def exchange(argv, data, stdout, stderr, code):
    return dict(argv=argv, input_hex=data.hex(), stdout_hex=stdout.hex(), stderr_hex=stderr.hex(), exit=code)


def check_filesystem(rows):
    results = [row for row in rows if row["id"] == "S06"]
    require(len(results) == 1 and results[0]["status"] == "pass" and re.fullmatch(
        r"Case (collision|distinct), Unicode (collision|distinct), 6 reserved slots, hidden metadata, "
        r"long path, open replacement (accepted|retried), hard link verified, symlink refused, "
        r"child lock denied then acquired", results[0]["observed"]), "Incomplete desktop filesystem trial")


def probe_lock(binary, save):
    def attempt(target):
        result = sp.run([binary, "--try-lock", target], stdin=sp.DEVNULL, capture_output=True, timeout=10)
        require(not result.stdout and (target != save or not result.stderr), "Unexpected lock output")
        return result.returncode

    # Use the host runtime to hold the same range as Orbit. A probe that
    # mistakes a missing path for contention must also fail verification.
    missing = save.with_name("absent.sav")
    with save.open("r+b") as owner:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(owner.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        held = attempt(save)
    return dict(held=held, released=attempt(save), missing=attempt(missing))


def verify(path, binary_sha256):
    from orbit_interaction import record
    report = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(report["binary_sha256"] == binary_sha256 and report["before"] == report["after"] == record(37).hex(),
            "Wrong counter image or modified profile")
    require(report["invalid"] == [exchange(args, data, out, b"", 2) for args, data, out in INVALID],
            "Unexpected response to invalid action")
    require(len(report["sessions"]) == len(COUNTERS), "Missing concurrent sessions")
    require(report.get("lock") == dict(held=3, released=0, missing=1)
            and all(type(value) is int for value in report["lock"].values()), "Incorrect file lock outcomes")
    pids = set()
    for row, (initial, data, out) in zip(report["sessions"], COUNTERS):
        pid = row["pid"]
        require(type(pid) is int and pid > 0 and pid not in pids, "Reused counter PID")
        pids.add(pid)
        require(type(row["exit"]) is int and row == dict(pid=pid, ready=f"{initial}\n",
                **exchange(["--count", str(initial), "--stream"], data, out, b"", 0)),
                "Incorrect counter stream, early exit or mixed replies")
    return dict(invalid=len(INVALID), simultaneous=len(pids), lock=report["lock"])


def stop(child):
    if child.poll() is None:
        child.kill()
    child.wait(timeout=5)


def exercise(binary, path):
    from orbit_interaction import record
    with tempfile.TemporaryDirectory(prefix="Counters Å雪 ") as temp:
        home = Path(temp)
        profile = ("Orbit Lab" if os.name == "nt" else
                   "Library/Application Support/Orbit Lab" if sys.platform == "darwin" else "orbit-lab")
        save = home / profile / "tally.sav"
        save.parent.mkdir(parents=True)
        save.write_bytes(record(37))
        env = dict(os.environ, HOME=temp, XDG_DATA_HOME=temp, USERPROFILE=temp, LOCALAPPDATA=temp)
        report = dict(binary_sha256=digest(binary), before=save.read_bytes().hex(), invalid=[], sessions=[])
        report["lock"] = probe_lock(binary, save)
        for args, data, _ in INVALID:
            child = sp.run([binary, *args], input=data, capture_output=True, timeout=10, cwd=home, env=env)
            report["invalid"].append(exchange(args, data, child.stdout, child.stderr, child.returncode))
            require(save.read_bytes() == record(37), "Invalid command modified saved data")
        # Kill and reap on timeout before joining any readers blocked on a pipe.
        with ThreadPoolExecutor(max_workers=4) as readers, ExitStack() as stack:
            active = []
            for initial, data, _ in COUNTERS:
                args = ["--count", str(initial), "--stream"]
                child = stack.enter_context(sp.Popen([binary, *args], cwd=home, env=env,
                                                     stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE))
                stack.callback(stop, child)
                active.append((child, args, data, readers.submit(child.stdout.readline, 8)))
            for child, args, _, ready in active:
                require(ready.result(timeout=10) == (args[1] + "\n").encode(), "Missing initial count")
            require(all(child.poll() is None for child, *_ in active), "Counters did not overlap")
            for child, args, data, ready in active:
                stdout, stderr = child.communicate(data, timeout=10)
                report["sessions"].append(dict(pid=child.pid, ready=ready.result().decode("ascii"),
                    **exchange(args, data, stdout, stderr, child.returncode)))
        report["after"] = save.read_bytes().hex()
        require(list(save.parent.iterdir()) == [save], "Unexpected profile writes")
        write_json(path, report)
        verify(path, digest(binary))
