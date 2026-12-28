"""Run independent, headless Orbit controls against a desktop executable.

Usage: python3 scripts/orbit_controls.py BINARY NEW_OUTPUT [--seed N | --compare REPORT_JSON]
Exit 1 indicates a failed probe. Exit 0 means the exercised probes succeeded, even
when a wider catalog case still needs evidence. Read report.json for those gaps.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import secrets
import signal
import socket
import struct
import subprocess as sp
import sys
import time

HEADER = "Wiz Å雪🧭".encode().ljust(16, b"\0")
VERSION = "orbit-controls-v1"
MEDIA = ("S04", "L03", "G05", "A01")
REQUEST = b"GET /probe HTTP/1.0\r\n\r\n"
BINARY = b"\x00\xff\r\n\x1a\x80\x00Z"
GAPS = {
    "L09": "A media comparison alone cannot establish parity across all languages and build profiles.",
    "P07": "Build cancellation, worker cancellation and descendant cleanup need separate fixtures.",
}


if os.name != "posix":
    GAPS["P05"] = "Console Ctrl+C and native terminal handles require Windows console tests."


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def fixture(seed=None):
    """16 header bytes, 16x16 RGBA, then 480 signed 16-bit little-endian samples."""
    edges = [-32768, 32767, -1, 1]
    if seed is None:
        pixels = bytes(c for a in range(256) for c in (17 * (a % 16), 17 * (a // 16), 255 - a, a))
        samples = edges + [abs(i % 48 - 24) * 2001 - 24012 for i in range(4, 480)]
    else:
        # A language-neutral byte stream. No dependency on a library's random shuffle.
        def block(kind, i):
            return sha256(VERSION.encode() + kind + struct.pack(">II", seed, i)).digest()

        alpha = sorted(range(256), key=lambda i: block(b"alpha", i))
        pixels = b"".join(block(b"rgb", i)[:3] + bytes([a]) for i, a in enumerate(alpha))
        samples = edges + [int.from_bytes(block(b"pcm", i)[:2], "little", signed=True)
                           for i in range(4, 480)]
        samples = [samples[i] for i in sorted(range(480), key=lambda j: block(b"order", j))]
    return HEADER + pixels + struct.pack("<480h", *samples)


def oracle(raw):
    require(len(raw) == 2000 and raw[:16] == HEADER, "Invalid reference input")
    expected = bytearray(raw)
    for i in range(16, 1040, 4):
        for channel in range(i, i + 3):
            quotient, remainder = divmod(raw[channel] * raw[i + 3], 255)
            expected[channel] = quotient + (remainder >= 128)
    for offset in range(1040, 2000, 2):
        sample, = struct.unpack_from("<h", raw, offset)
        half = (abs(sample) >> 1) * (-1 if sample < 0 else 1)
        struct.pack_into("<h", expected, offset, half)
    return bytes(expected)


def compare_bytes(case, raw, expected, actual):
    require(len(actual) == 2000, f"Expected 2000 bytes, got {len(actual)}")
    if case == "L03":
        for i, (before, after) in enumerate(zip(struct.unpack("<480h", raw[1040:]),
                                                struct.unpack("<480h", actual[1040:]))):
            wanted = int(before * 0.5)
            require(after == wanted, f"sample {i}, byte {1040 + i * 2}: expected {wanted}, got {after}")
        return
    lo, hi = {"S04": (0, 16), "G05": (16, 1040), "A01": (1040, 2000)}[case]
    for i in range(lo, hi):
        if expected[i] == actual[i]:
            continue
        location = "header"
        if case == "G05":
            pixel, channel = divmod(i - 16, 4)
            location = f"pixel ({pixel % 16},{pixel // 16}) {'RGBA'[channel]}"
        if case == "A01":
            location = f"sample {(i - 1040) // 2}"
        raise ValueError(f"{location}, byte {i}: expected {expected[i]}, got {actual[i]}")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON field {key!r}")
        result[key] = value
    return result


def read_report(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1024 * 1024,
            f"Missing or invalid report {path.name}")
    doc = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(isinstance(doc, dict), "Expected a report object")
    return doc


def validate_selection(doc, case, code):
    require(doc.get("schema") == 1 and doc.get("seed") == 42 and doc.get("running") is False
            and doc.get("selection") == case and doc.get("language") == "C++",
            f"Wrong report metadata for {case}")
    rows = doc.get("cases")
    require(isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict),
            "Expected one selected case")
    row = rows[0]
    require(row.get("id") == case and all(isinstance(row.get(k), str) and row[k].strip()
                                          for k in ("name", "expected", "observed")), "Missing case evidence")
    status = row.get("status")
    allowed = {"pass"} if case in MEDIA + ("S05", "P01", "P02") else {"pending", "blocked", "pass"}
    require(status in allowed and code == (0 if status == "pass" else 3),
            f"Unexpected {case} status {status!r}, exit {code}")
    return status


class Driver:
    def __init__(self, binary, output, seed):
        self.binary = binary.resolve(strict=True)
        require(self.binary.is_file(), "Expected an executable file")
        self.output = output.absolute()
        self.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.work = self.output / "Controls Å雪 🧭"
        self.work.mkdir()
        self.seed = seed
        self.commands = []
        self.cases = {}
        self.vectors = {}

    def invoke(self, folder, args, setup=None, stdin=b"", tty=None):
        cwd = self.work / folder
        cwd.mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items()
               if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "LANG", "LC_ALL",
                                "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"}}
        for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"):
            env[key] = str(cwd)
        event = {"cwd": cwd.relative_to(self.output).as_posix(), "argv": args}
        self.commands.append(event)
        started = time.monotonic()
        streams = dict(stdin=sp.PIPE, stdout=sp.PIPE)
        if tty:
            channel, fd = tty
            streams[channel] = fd
            event["terminal"] = channel
        if stdin:
            event.update(stdin_sha256=digest(stdin), stdin_size=len(stdin))
        with sp.Popen([self.binary, *args], cwd=cwd, env=env, **streams,
                      stderr=sp.PIPE, start_new_session=(os.name == "posix")) as proc:
            try:
                if setup:
                    setup(proc)
                stdout, stderr = proc.communicate(stdin if streams["stdin"] == sp.PIPE else None, timeout=15)
                stdout = stdout or b""
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                event.update(exit=proc.returncode, elapsed_ms=round((time.monotonic() - started) * 1000, 3))
        event.update(stdout_hex=stdout.hex(), stderr_hex=stderr.hex())
        return proc.returncode, stdout, stderr

    def selection(self, case):
        filename = f"result '{case}' 雪.json"
        code, stdout, stderr = self.invoke("reports", [
            "--suite", "full", "--case", case, "--seed", "42", "--report", filename])
        require(not stdout and not stderr, f"Unexpected console output for {case}")
        return validate_selection(read_report(self.work / "reports" / filename), case, code)

    def prepare_media(self):
        for name, seed in (("canonical", None), ("seeded", self.seed)):
            folder = self.work / name
            folder.mkdir()
            source = folder / "input 'Å' 🧭.bin"
            dest = folder / "output 雪.bin"
            raw = fixture(seed)
            expected = oracle(raw)
            source.write_bytes(raw)
            (folder / "expected.bin").write_bytes(expected)
            result = self.invoke(name, ["--transform", source.name, dest.name])
            require(result == (0, b"", b""), f"{name} transform failed: {result!r}")
            require(source.read_bytes() == raw, f"{name} source was modified")
            require(dest.is_file() and not dest.is_symlink(), f"Missing {name} output")
            data = dest.read_bytes()
            self.vectors[name] = dict(input_sha256=digest(raw), expected_sha256=digest(expected),
                                      output_sha256=digest(data))
            yield name, raw, expected, data

    def invalid_media(self):
        folder = self.work / "reject"
        folder.mkdir()
        original = fixture(self.seed)
        source, dest = folder / "input.bin", folder / "output.bin"
        for raw in [b"", original[:1], original[:15], original[:16], original[:-1],
                    original + b"x", b"!" + original[1:]]:
            source.write_bytes(raw)
            result = self.invoke("reject", ["--transform", source.name, dest.name])
            require(result == (2, b"", b"") and set(folder.iterdir()) == {source}
                    and source.read_bytes() == raw, f"Bad input ({len(raw)} bytes) created or changed a file")
        source.write_bytes(original)
        dest.write_bytes(b"keep")
        require(self.invoke("reject", ["--transform", source.name, dest.name]) == (2, b"", b"")
                and dest.read_bytes() == b"keep", "Existing output was replaced")
        return "Rejected six invalid lengths, a changed header and an existing destination"

    def usage(self):
        folder = self.work / "misuse"
        folder.mkdir()
        marker = folder / "user data"
        marker.write_bytes(b"keep")
        bad = [["--unknown"], ["--watch", "--check"], ["--watch", "--suite", "full"],
               ["--case", "S04"], ["--suite", "wrong"], ["--suite", "full", "--case", "X99"],
               ["--check", "--suite", "full"], ["--seed", "-1"], ["--suite", "full", "--seed", "4294967296"],
               ["--transform", "missing"], ["--count", "3", "add", "bogus"], ["--count", "1000", "undo"],
               ["--count", "+1", "reset"], ["--count", "0"], ["--probe-loopback", "65536"]]
        for argv in bad:
            code, stdout, stderr = self.invoke("misuse", argv)
            require(code == 2 and stdout == b"", f"Invalid arguments accepted: {argv!r}")
            if argv == ["--unknown"]:
                require(b"Usage" in stderr, "Missing usage diagnostic on stderr")
            require(marker.read_bytes() == b"keep" and set(folder.iterdir()) == {marker}, "Fixture changed")
        return f"{len(bad)} usage errors returned 2, empty stdout, user fixture intact"

    def parallel(self):
        def count(i):
            initial = (self.seed + i * 53) % 970
            steps = ["add"] * (i + 1) + ["undo"]
            expected = initial + i
            if i == 0:
                initial, steps, expected = 0, ["undo"], 0
            elif i == 1:
                initial, steps, expected = 999, ["add"], 999
            elif i == 2:
                steps, expected = ["reset", "add"], 1
            reply = self.invoke(f"child {i}", ["--count", str(initial), *steps])
            require(reply == (0, f"{expected}\n".encode(), b""), f"Child {i} expected {expected}, got {reply!r}")
            return expected

        with ThreadPoolExecutor(max_workers=4) as pool:
            values = list(pool.map(count, range(12)))
        return f"12 isolated tally results matched: {values}"

    def transfer(self, action):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(5)

            def peer(proc):
                connection, _ = listener.accept()
                with connection:
                    connection.settimeout(5)
                    request = bytearray()
                    while len(request) < len(REQUEST):
                        part = connection.recv(len(REQUEST) - len(request))
                        require(part, "Early close before test was ready")
                        request.extend(part)
                    require(request == REQUEST, "Unexpected loopback request")
                    if action == "pipe":
                        connection.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n" + BINARY)
                        connection.shutdown(socket.SHUT_WR)
                    elif action == "interrupt":
                        proc.send_signal(signal.SIGINT)
                    elif action == "deadline":
                        try:
                            proc.wait(timeout=0.1)
                        except sp.TimeoutExpired:
                            proc.kill()
                        else:
                            raise ValueError("Child exited before deadline")
                    elif action == "idle":
                        start = time.monotonic()
                        proc.wait(timeout=5)
                        require(1.5 <= time.monotonic() - start <= 5, "Idle deadline outside tolerance")
                    proc.wait(timeout=5)
                    try:
                        require(connection.recv(1) == b"", "Trailing bytes from child")
                    except ConnectionResetError:
                        require(action in ("deadline", "interrupt", "idle"), "Unexpected connection reset")

            return self.invoke(action, ["--probe-loopback", str(listener.getsockname()[1])], peer)

    def pipes(self):
        require(self.transfer("pipe") == (0, BINARY, b""), "Binary stdout was changed")
        reply = self.invoke("pipes", ["--count", "2", "undo"], stdin=b"\x00\xff\n")
        require(reply == (0, b"1\n", b""), "Unexpected output with redirected stdin")
        raw = fixture(self.seed)
        command = ["--transform-stdio"]
        require(self.invoke("pipes", command, stdin=raw) == (0, oracle(raw), b""),
                "Binary stdin or stdout did not match the independent vector")
        for bad in (b"", raw[:-1], raw + b"x", b"!" + raw[1:]):
            code, out, error = self.invoke("pipes", command, stdin=bad)
            require(code == 2 and not out and b"2000-byte" in error, "Bad record produced output")
        detail = "Unicode cwd and arguments, exact binary pipes, EOF, four invalid inputs and separate stderr"
        if os.name == "posix":
            require(self.transfer("interrupt") == (-signal.SIGINT, b"", b""), "SIGINT did not stop the child")
            import select
            for channel in ("stdin", "stdout"):
                master, slave = os.openpty()
                try:
                    code, out, error = self.invoke("terminal", command, stdin=raw, tty=(channel, slave))
                    require(code == 2 and not out and b"Redirect" in error, f"Failed {channel} TTY detection")
                    require(not select.select([master], [], [], 0)[0], "Wrote binary data to a terminal")
                finally:
                    os.close(slave)
                    os.close(master)
            detail += ", SIGINT and interactive stdin/stdout refusal"
        else:
            detail += ". Console Ctrl+C unverified on this platform"
        return detail

    def deadlines(self):
        require(self.transfer("idle") == (2, b"", b""), "Idle transfer did not exit 2")
        code, stdout, stderr = self.transfer("deadline")
        require(code != 0 and not stdout and not stderr, "Deadline did not abort a busy child cleanly")
        return "Busy loopback transfer timed out, forced cancellation closed the socket and reaped the child"

    def run(self, baseline=None):
        binary_hash = digest(self.binary.read_bytes())
        started = datetime.now(timezone.utc).isoformat()
        media = []
        media_error = ""
        try:
            media.extend(self.prepare_media())
        except (OSError, ValueError, sp.SubprocessError) as error:
            media_error = str(error)

        def verify(case):
            require(not media_error and len(media) == 2, media_error or "Incomplete transforms")
            for name, raw, expected, actual in media:
                try:
                    compare_bytes(case, raw, expected, actual)
                except ValueError as error:
                    raise ValueError(f"{name}: {error}") from error
            return "Canonical and seeded outputs matched the independent reference"

        def parity():
            for case in MEDIA:
                verify(case)
            if baseline is None:
                return "Reference bytes matched. No second build supplied"
            require(baseline["vectors"] == self.vectors, "Media digests differ from the comparison build")
            return "Both runs and independent oracles agree on all 4000 transformed bytes"

        tests = {
            "S04": ("Two exact 2000-byte outputs with matching UTF-8 headers", lambda: verify("S04")),
            "S05": ("Exit 2, no partial or stale output", self.invalid_media),
            "L03": ("480 signed divisions per vector truncated toward zero", lambda: verify("L03")),
            "G05": ("256 RGBA pixels per vector with each alpha once", lambda: verify("G05")),
            "A01": ("Exact 960-byte S16LE output per vector", lambda: verify("A01")),
            "P01": ("Exit 2, empty stdout and preserved data", self.usage),
            "P02": ("Independent counts from concurrent launches", self.parallel),
            "P05": ("Unicode paths, pipes, EOF, stderr and interruption", self.pipes),
            "P07": ("Enforced deadlines and child cleanup", self.deadlines),
            "L09": ("Independent versioned media oracle and cross-build comparison", parity),
        }
        for case, (expected, probe) in tests.items():
            row = self.cases[case] = {"expected": expected, "owner": "external desktop controls"}
            row["application_report"] = f"{self.work.name}/reports/result '{case}' 雪.json"
            begin = time.monotonic()
            try:
                row["application_status"] = self.selection(case)
                row["observed"] = probe()
                row["status"] = "blocked" if case in GAPS else "pass"
                if case in GAPS:
                    row["remaining"] = GAPS[case]
            except (OSError, ValueError, sp.SubprocessError) as error:
                row.update(status="fail", observed=str(error))
            row["elapsed_ms"] = round((time.monotonic() - begin) * 1000, 3)
        stable = digest(self.binary.read_bytes()) == binary_hash
        report = dict(schema=VERSION, seed=self.seed, started_utc=started, binary=self.binary.name,
                      binary_sha256=binary_hash, binary_unchanged=stable,
                      driver_sha256=digest(Path(__file__).read_bytes()), python=platform.python_version(),
                      os=platform.system(), os_release=platform.release(), machine=platform.machine(),
                      vectors=self.vectors, cases=self.cases, commands=self.commands)
        if baseline:
            report["comparison_binary_sha256"] = baseline["binary_sha256"]
        (self.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return stable and all(row["status"] != "fail" for row in self.cases.values())


def comparison(path):
    report = read_report(path)
    require(report.get("schema") == VERSION and type(report.get("seed")) is int
            and 0 <= report["seed"] < 2**32 and report.get("binary_unchanged") is True
            and isinstance(report.get("binary_sha256"), str) and len(report["binary_sha256"]) == 64
            and isinstance(report.get("vectors"), dict) and isinstance(report.get("cases"), dict),
            "Incomplete comparison report")
    for name, seed in (("canonical", None), ("seeded", report["seed"])):
        raw = fixture(seed)
        answer = digest(oracle(raw))
        require(report["vectors"].get(name) == dict(input_sha256=digest(raw), expected_sha256=answer,
                                                    output_sha256=answer), f"Invalid {name} baseline vector")
    for case in MEDIA:
        row = report["cases"].get(case)
        require(isinstance(row, dict) and row.get("status") == "pass", f"Baseline {case} did not pass")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path, help="New evidence directory")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--seed", type=int, help="Unsigned 32-bit seed. By default generate a fresh seed")
    choice.add_argument("--compare", type=Path, help="Replay the seed in a previous report.json")
    args = parser.parse_args()
    try:
        baseline = comparison(args.compare) if args.compare else None
        seed = baseline["seed"] if baseline else args.seed
        if seed is None:
            seed = secrets.randbits(32)
        require(0 <= seed < 2**32, "Seed must be an unsigned 32-bit integer")
        driver = Driver(args.binary, args.output, seed)
        success = driver.run(baseline)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Seed {seed}. Report saved in {args.output / 'report.json'}")
    for case, row in driver.cases.items():
        print(case, row["status"], row["observed"], row.get("remaining", ""))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
