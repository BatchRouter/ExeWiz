"""Check an explicitly trusted GrepWiz package against its installed Linux CLI."""
import argparse
import hashlib
import os
from pathlib import Path
import pty
import select
import signal
import statistics
import subprocess
import tempfile
import time


def interrupt(command, env):
    # Use a private foreground process group. Only the test PTY receives Ctrl+C.
    pid, fd = pty.fork()
    if pid == 0:
        try:
            os.chdir(env["HOME"])
            os.execve(command[0], command, env)
        finally:
            os._exit(127)
    child_fd = None
    try:
        # Wait for the companion to start. Observe only this test's child.
        deadline = time.monotonic() + 120
        children = Path(f"/proc/{pid}/task/{pid}/children")
        while time.monotonic() < deadline:
            for child in children.read_text().split():
                if Path(f"/proc/{child}/exe").readlink().name == "ewz-cli":
                    child_fd = os.pidfd_open(int(child))
                    break
            if child_fd is not None:
                break
            if select.select([fd], [], [], 0.05)[0]:
                raise RuntimeError("The packaged command reported an error before startup")
        else:
            raise TimeoutError("The packaged command did not start")
        os.write(fd, b"\x03")
        if not select.select([child_fd], [], [], 5)[0]:
            raise RuntimeError("The child survived the terminal interrupt")
        with os.fdopen(os.pidfd_open(pid), "rb", buffering=0) as parent:
            if not select.select([parent], [], [], 5)[0]:
                raise TimeoutError("The foreground process did not stop")
        _, status = os.waitpid(pid, 0)
        pid = None
        if os.waitstatus_to_exitcode(status) not in (-signal.SIGINT, 130):
            raise RuntimeError(f"Unexpected interrupt status {status}")
    finally:
        if child_fd is not None:
            os.close(child_fd)
        os.close(fd)
        if pid is not None:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)


def compare(baseline, candidate, direct, package):
    """Alternate two locked release builds with identical stdin and a shared warm profile."""
    payload = "line 1\nÅ雪🧭\n".encode()
    args = ["-F", "Å雪🧭", "-"]
    tools = {"baseline": baseline, "candidate": candidate}
    times = {key: [] for key in tools}
    with tempfile.TemporaryDirectory() as work:
        env = dict(os.environ, HOME=work, EXEWIZ_HOME=str(Path(work) / "profile"))
        ref = subprocess.run([*direct, *args], input=payload, capture_output=True,
                             check=True, timeout=60, env=env)
        for i in range(7):
            for key in (list(tools) if i % 2 == 0 else list(tools)[::-1]):
                start = time.perf_counter()
                result = subprocess.run([tools[key], "exec", "--yes", package, "--", *args],
                                        input=payload, capture_output=True, env=env, cwd=work,
                                        timeout=60, check=True)
                elapsed = round((time.perf_counter() - start) * 1000, 3)
                if result.stdout != ref.stdout or not result.stdout or result.stderr or ref.stderr:
                    raise ValueError(f"{key} output mismatch")
                if i:  # Both tools get a warm-up. Exclude both from the comparison.
                    times[key].append(elapsed)
    for name, samples in times.items():
        print(f"{name} warm ms {samples}, median {statistics.median(samples):.3f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    parser.add_argument("gwz", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--baseline", type=Path, help="Compare a previous ewiz build with the candidate")
    args = parser.parse_args()
    package = args.package.resolve(strict=True)
    with package.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    if sha != "ff6acbf2f13884f6d2458cf1a61e118d0a60c6bd78480adf23c0891a847e523c":
        raise ValueError("This test requires the reviewed GrepWiz setup archive")
    cli = [str(args.ewiz.resolve(strict=True)), "exec", "--yes", str(package), "--"]
    direct = [str(args.gwz.resolve(strict=True))]
    if args.baseline:
        compare(args.baseline.resolve(strict=True), cli[0], direct, package)
    with tempfile.TemporaryDirectory(prefix="EWZ å ") as temp:
        env = dict(os.environ, HOME=temp, EXEWIZ_HOME=str(Path(temp) / "profile"))
        name = "a file 雪.txt"
        data = "other line\nÅ雪🧭 $(literal)\n".encode()
        (Path(temp) / name).write_bytes(data)
        for arguments, expected in [(["-F", "Å雪🧭 $(literal)", name], 0), (["-F", "Å雪🧭", "-"], 0),
                                    (["absent", name], 1), (["[", "-"], 2)]:
            results = []
            for prefix in (direct, cli):
                start = time.monotonic()
                result = subprocess.run(prefix + arguments, cwd=temp, env=env, input=data,
                                        capture_output=True, timeout=120)
                print(Path(prefix[0]).name, arguments, result.returncode, round(time.monotonic() - start, 3))
                results.append((result.returncode, result.stdout, result.stderr))
            if results[0] != results[1] or results[0][0] != expected:
                raise ValueError(f"Different command results: {results!r}")
            if expected == 0 and ("Å雪🧭".encode() not in results[0][1] or results[0][2]):
                raise ValueError("Wrong standard output")
            if expected == 2 and (results[0][1] or not results[0][2]):
                raise ValueError("Wrong error stream")
        interrupt(cli + ["-F", "waiting", "-"], env)
        print("PASS literal arguments, Unicode, working directory, binary streams, exits and Ctrl+C")


if __name__ == "__main__":
    main()
