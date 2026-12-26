"""Measure ELF dependencies and live mappings for the four reviewed Sum programs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from check_source import PINS, SUM, target


def command(*args):
    return subprocess.check_output(args, text=True, timeout=180, env=dict(os.environ, LC_ALL="C"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(binary):
    dynamic = command("readelf", "--dynamic", "--wide", binary)
    headers = command("readelf", "--program-headers", "--wide", binary)
    needed = sorted(re.findall(r"\(NEEDED\).*?\[(.*?)\]", dynamic))
    interpreter = re.search(r"Requesting program interpreter: (.*?)\]", headers)
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as child:
        try:
            # Withhold EOF so this specific child remains alive while we sample it.
            proc = Path("/proc") / str(child.pid)
            time.sleep(0.1)
            if child.poll() is not None or digest(proc / "exe") != digest(binary):
                raise ValueError("Unexpected running executable")
            arch = target(proc / "exe")
            names = set()
            for line in (proc / "maps").read_text().splitlines():
                fields = line.split(maxsplit=5)
                if len(fields) == 6 and "x" in fields[1] and fields[5].startswith("/"):
                    path = Path(fields[5])
                    if path != binary:
                        names.add(path.name)
            stdout, stderr = child.communicate(b"2 -5 9\n", timeout=10)
            if (child.returncode, stdout, stderr) != (0, b"6\n", b""):
                raise ValueError("Live program failed its input/output check")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    return {"target": arch, "executable_sha256": digest(binary), "needed": needed,
            "loader": Path(interpreter[1]).name if interpreter else None,
            "executable_mappings": sorted(names)}


def measure(ewiz):
    host = target(ewiz)
    if not host.startswith("linux/"):
        raise ValueError("This measurement requires Linux and procfs")
    versions = {name: command(name, "--version").splitlines()[0]
                for name in ("cc", "c++", "rustc", "ld", "readelf")}
    versions["go"] = command("go", "version").strip()
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for ext, pin in PINS.items():
            package = Path(tmp) / f"{ext}.ewz"
            binary = Path(tmp) / f"sum-{ext}"
            command(ewiz, "lab", "pack-source", SUM / ("main." + ext), package)
            if digest(package) != pin:
                raise ValueError("Sum package no longer matches the reviewed input")
            command(ewiz, "lab", "compile-source", package, "--sha256", pin, binary)
            result = inspect(binary)
            if result["target"] != host:
                raise ValueError("Unexpected live CPU architecture")
            results[ext] = dict(result, package_sha256=pin)
    return {"tools_on_path": versions, "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    print(json.dumps(measure(parser.parse_args().ewiz.resolve(strict=True)), indent=2))
