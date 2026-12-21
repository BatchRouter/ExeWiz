"""Compare process launch and a fixed workload using only locally compiled inputs."""
import json
import platform
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

SOURCE = Path(__file__).with_name("workload.rs").resolve()


def run(*args):
    return subprocess.check_output(args, cwd=work, timeout=60).strip()


def measure(command):
    start = time.perf_counter_ns()
    result = run(*command)
    elapsed = time.perf_counter_ns() - start
    if result != expected:
        raise RuntimeError(f"unexpected result from {command[0]}: {result!r}")
    return elapsed


with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    flags = ["-O", "-C", "strip=symbols", str(SOURCE)]
    run("rustc", *flags, "-o", "native")
    run("rustc", *flags, "--target", "wasm32-wasip1", "-o", "app.wasm")
    start = time.perf_counter_ns()
    run("wasmtime", "compile", "-C", "cache=n", "app.wasm", "-o", "app.cwasm")
    compile_ns = time.perf_counter_ns() - start
    # Never load precompiled code from a package or a shared cache.
    cases = {
        "native": ["./native"],
        "compile_and_run": ["wasmtime", "run", "-C", "cache=n", "app.wasm"],
        "precompiled": ["wasmtime", "run", "--allow-precompiled", "app.cwasm"],
    }
    expected = run("./native")
    samples = {key: [] for key in cases}
    for cmd in cases.values():
        measure(cmd)
    order = list(cases)
    for _ in range(21):
        for key in order:
            samples[key].append(measure(cases[key]))
        order = order[1:] + order[:1]
    print(json.dumps({
        "os": platform.system(), "arch": platform.machine(),
        "rustc": run("rustc", "--version").decode(),
        "wasmtime": run("wasmtime", "--version").decode(),
        "result": expected.decode(), "compile_ns": compile_ns,
        "bytes": {file: (work / file).stat().st_size for file in ("native", "app.wasm", "app.cwasm")},
        "median_ns": {key: statistics.median(values) for key, values in samples.items()},
        "samples_ns": samples,
    }, indent=2))
