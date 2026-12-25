"""Build reviewed Orbit Lab sources using the ordinary toolchain for each target.

This driver lives outside both applications. Its optional test mode targets only
disposable virtual devices. No application signing credentials are needed.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
import platform
import re

from qualify_orbit import IDS, pinned, unique
from orbit_build_checks import fingerprint, inspect_native, reviewed_sources, verify_archive, write_json
from orbit_database import observe
import orbit_android_tls
import orbit_children
import orbit_extension
import orbit_transport
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess as sp
import sys
import tempfile
import time
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests/orbit"
ANDROID = "org.orbitlab.android"
IOS = "org.orbitlab.ios"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def output(*args):
    return sp.check_output(args, text=True).strip()


@contextmanager
def build_workspace(out, stable):
    """Reuse a path spelling across clean Windows jobs, never a build tree."""
    if not stable:
        with tempfile.TemporaryDirectory(prefix="Orbit baseline ") as tmp:
            yield Path(tmp)
        return
    work = out / "stage"
    work.mkdir()
    try:
        yield work
    finally:
        shutil.rmtree(work)


def stage_project(source, destination):
    """Populate an absent directory, never merging with an earlier build."""
    shutil.copytree(source, destination, symlinks=True)
    require(not any(p.is_symlink() for p in destination.rglob("*")), "Unexpected source link")
    require(fingerprint(destination) == fingerprint(source), "Staged sources changed")


def check_apk(path):
    """Check actual ELF machine headers in both slices, independently of their names."""
    with ZipFile(path) as apk:
        for abi, machine in (("arm64-v8a", 183), ("x86_64", 62)):
            libs = [n for n in apk.namelist() if n.startswith(f"lib/{abi}/")
                    and n.endswith(".so") and not n.endswith("/libc++_shared.so")]
            require(libs, f"No application library for {abi}")
            for name in libs:
                with apk.open(name) as f:
                    header = f.read(20)
                require(len(header) == 20 and header[:6] == b"\x7fELF\x02\x01"
                        and struct.unpack_from("<HH", header, 16) == (3, machine),
                        f"Expected a 64-bit {abi} shared object in {name}")


def android_libraries(path):
    """Fingerprint actual unmodified ELF bytes, independent of APK signing and ZIP metadata."""
    expected = {f"lib/{abi}/lib{name}.so" for abi in ("arm64-v8a", "x86_64")
                for name in ("orbit", "orbit_extension")}
    with ZipFile(path) as apk:
        names = [name for name in apk.namelist() if name.endswith(".so")]
        require(len(names) == len(set(names)) and expected <= set(names), "Missing or duplicate APK libraries")
        return {name: sha256(apk.read(name)).hexdigest() for name in sorted(names)}


def android_library_record(out):
    normal, rebuilt = [android_libraries(out / name / "OrbitLab-debug.apk") for name in ("direct", "packaged")]
    changed = sorted(name for name in normal.keys() | rebuilt.keys() if normal.get(name) != rebuilt.get(name))
    return dict(direct=normal, packaged=rebuilt, different=changed)


def compare_android_libraries(out):
    evidence = android_library_record(out)
    (out / "native-libraries.json").write_text(json.dumps(evidence, indent=2) + "\n")
    require(not evidence["different"], f"Android native libraries differ: {evidence['different']}")


def check_report(report):
    for key in ("fps", "medianMs", "p95Ms"):
        value = float(report[key])
        require(math.isfinite(value) and value > 0, f"Bad measurement for {key}")
    require(float(report["p95Ms"]) >= float(report["medianMs"]), "Invalid frame percentiles")
    require(int(report["passed"]) > 0 and int(report["failed"]) == 0
            and int(report["untested"]) >= 0, "In-app checks failed")


def check_trial(report):
    check_report(report)
    for k in ("passed", "failed", "untested", "frames"):
        require(str(report[k]).isdigit(), f"Invalid {k}")
    require(int(report["passed"]) == 4 and int(report["untested"]) == 0
            and int(report["frames"]) > 1, "Incomplete C++ trial")
    elapsed = float(report.get("elapsed", report.get("seconds", 0)))
    require(math.isfinite(elapsed) and elapsed >= 6, "Trial shorter than a full cycle")
    require(abs(float(report["fps"]) - int(report["frames"]) / elapsed) < 0.1,
            "Frame count and rate disagree")
    names = ("model", "timing", "shape", "image")
    require(set(report["checks"]) == set(names) and all(report["checks"][k] is True for k in names),
            "Missing per-case results")
    if "intervalsMs" in report:
        samples = sorted(report["intervalsMs"])
        require(len(samples) == int(report["frames"])
                and all(math.isfinite(x) and x > 0 for x in samples), "Invalid frame intervals")
        for key, index in (("medianMs", (len(samples) - 1) // 2),
                           ("p95Ms", (95 * len(samples) - 1) // 100)):
            require(abs(float(report[key]) - samples[index]) < 0.1, f"Bad percentile {key}")


def check_graphics(data):
    """Recompute the reported metrics and check both sets of GPU readbacks."""
    check_trial(data)
    for key in ("renderer", "glVersion"):
        require(isinstance(data.get(key), str) and data[key].strip() and
                not data[key].startswith("Unknown"), f"Missing graphics {key}")
    times = data.get("intervalsMs")
    require(isinstance(times, list) and all(type(t) in (float, int) for t in times),
            "Missing raw frame times")
    require(math.isclose(math.fsum(times), 1000 * data["elapsed"], abs_tol=1e-6),
            "Raw frame times do not add up to elapsed time")
    require(type(data.get("slowFramesOver60Hz")) is int and
            data["slowFramesOver60Hz"] == sum(t > 1000 / 60 for t in times), "Wrong slow frame count")
    pairs = data.get("samples")
    require(isinstance(pairs, list) and len(pairs) == 3 and
            all(isinstance(pair, list) and len(pair) == 2 and
                all(type(value) is int and 0 < value < 2**64 for value in pair) for pair in pairs),
            "Invalid GPU readback")
    require(all(len(set(panel)) > 1 for panel in zip(*pairs)), "Frozen panel")


def check_image_formats(rows):
    def signature(rgba):
        value = 2166136261
        for byte in bytes.fromhex(rgba):
            value = (value ^ byte) * 16777619 & 0xffffffff
        return value

    straight = signature("ff0000ff 00ff007f 0000ff40 ffffff00")
    opaque = signature("ff0000ff 00ff00ff 0000ffff ffffffff")
    animated = signature("00000000 ed4723ff 1d5dffff ed4723ff")
    expected = (f"PNG {straight}, BMP24 {opaque}, BMP32 {straight}, GIF {animated}, "
                f"QOI {straight}, linear {straight}, sRGB/1, Orbit, 50+90 ms, 466 rejections")
    matches = [row for row in rows if row["id"] == "G09"]
    require(len(matches) == 1 and matches[0]["status"] == "pass"
            and matches[0]["observed"] == expected, "G09 image evidence mismatch")
    return expected


def check_rendered_catalog(path, *, windows=None, images=False, android=False):
    doc = json.loads(path.read_bytes(), object_pairs_hook=unique)
    if images:
        check_image_formats(doc["cases"])
    states = {row["id"]: row["status"] for row in doc["cases"]}
    for case in ("G01", "G02", "G03", "G04", "G06", "G10"):
        require(states.get(case) == "pass", f"{case} did not complete successfully")
    require(states.get("S10") == "pass", "Missing SQLite and archive results")
    if windows is None:
        windows = platform.system() == "Windows"
    if not android:
        orbit_children.check_filesystem(doc["cases"])
    orbit_transport.check_http(doc["cases"])
    orbit_transport.check_streaming(doc["cases"], windows)
    orbit_extension.check_exports(doc, windows)
    check_graphics(doc["graphics"])
    return doc["graphics"]


def check_catalog(path, code=None):
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    rows = data["cases"]
    require(data["language"] == "C++" and data["schema"] == 1 and data["running"] is False
            and data["seed"] == 42 and data["selection"] == "", "Wrong catalog session")
    require([row["id"] for row in rows] == IDS, "Missing, duplicate or reordered cases")
    for row in rows:
        require(row["status"] in {"pass", "fail", "pending", "blocked", "cancelled"}
                and row["name"].strip() and row["expected"].strip() and row["observed"].strip()
                and (row["status"] != "pass" or row["observed"].strip() != "Not run"),
                f"Invalid case record {row['id']}")
    statuses = {row["id"]: row["status"] for row in rows}
    counts = Counter(statuses.values())
    print("C++ catalog", path.parent.name, dict(counts), flush=True)
    require(not counts["fail"] and not counts["cancelled"],
            f"Failing or cancelled rows in {path}")
    if code is not None:
        require(code == (0 if counts["pass"] == len(IDS) else 3), "Inconsistent suite exit")
    return statuses


def check_queue(stats, row):
    require(all(type(stats.get(key)) is int for key in ("queue_us", "queue_delivered", "queue_after_cancel"))
            and stats["queue_us"] > 0 and stats["queue_delivered"] == 1024 and stats["queue_after_cancel"] == 769
            and "Queue delivered 1024 then 769 after cancellation." in row["observed"],
            "Missing queue delivery or cancellation evidence")


def check_parallel(path, serial=False):
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    stats = data["parallel"]
    keys = ("logical_cpus", "workers", "peak_tasks", "batches", "elapsed_us")
    require(all(type(stats[k]) is int and stats[k] > 0 for k in keys), "Invalid parallel counters")
    limit = 1 if serial else min(8, stats["logical_cpus"])
    require(stats["workers"] == limit and stats["peak_tasks"] <= limit and stats["batches"] == 32,
            "Incomplete workload or unexpected worker count")
    row = next(r for r in data["cases"] if r["id"] == "P08")
    require(row["status"] in ("pass", "blocked") and "32/32 batches" in row["observed"],
            "Missing P08 workload result")
    check_queue(stats, row)
    return stats


def comparison_summary(out, digest, normal, rebuilt):
    """Report partial runs separately from qualification, even when both builds agree."""
    keys = ("pass", "fail", "blocked", "pending", "cancelled")
    lines = ["## Orbit Lab C++ comparison", "", f"Source EWZ `{digest}`", "",
             "| Build | Pass | Fail | Blocked | Pending | Cancelled |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for variant, statuses in (("Ordinary", normal), ("EWZ", rebuilt)):
        counts = Counter(statuses.values())
        lines.append(f"| {variant} | " + " | ".join(str(counts[k]) for k in keys) + " |")
    lines.extend(["", "These counts cover application checks only. Release review is separate.", ""])
    for key in keys[1:]:
        ids = [case for case in IDS if normal[case] == key or rebuilt[case] == key]
        if ids:
            lines.append(f"- {key.capitalize()} in either build — " + ", ".join(ids))
    text = "\n".join(lines) + "\n"
    (out / "comparison.md").write_text(text, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(text)


def wait_for(read, seconds=100):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = read()
        if result:
            return result
        time.sleep(1)
    raise TimeoutError("App did not report a result")


def android_interactions(adb, out):
    """Run on the already verified, disposable emulator with a separate test APK."""
    test = ANDROID + ".test"
    component = test + "/" + ANDROID + ".OrbitInteraction"
    sp.run([*adb, "install", str(out / "OrbitLab-controls.apk")], check=True, timeout=100)
    try:
        processes = set()
        for phase in ("controls", "reopen"):
            sp.run([*adb, "shell", "am", "force-stop", ANDROID], check=True, timeout=20)
            command = [*adb, "shell", "am", "instrument", "-w", "-e", "phase", phase, component]
            result = sp.run(command, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=140)
            (out / (phase + ".log")).write_bytes(result.stdout)
            log = result.stdout.decode("utf-8", errors="replace")
            pid = re.search(r"^INSTRUMENTATION_RESULT: pid=([0-9]+)\s*$", log, re.M)
            require(result.returncode == 0 and pid and pid.group(1) not in processes
                    and f"INSTRUMENTATION_RESULT: orbit={phase} passed" in log
                    and "INSTRUMENTATION_CODE: -1" in log, log[-3000:])
            processes.add(pid.group(1))
            png = sp.check_output([*adb, "exec-out", "run-as", ANDROID,
                                   "cat", f"files/{phase}.png"], timeout=25)
            require(png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) > 5000,
                    "Missing interaction screenshot")
            (out / (phase + ".png")).write_bytes(png)
        orbit_android_tls.run(adb, out)
    finally:
        sp.run([*adb, "uninstall", test], check=True, timeout=60)


def android_test(apk, device, out):
    adb = ["adb", "-s", device]
    require(device.startswith("emulator-") and
            output(*adb, "shell", "getprop", "ro.kernel.qemu") == "1",
            "Use a fresh Android emulator")
    require(not output(*adb, "shell", "pm", "list", "packages", ANDROID),
            "Use an empty emulator without Orbit Lab")
    sp.run([*adb, "install", str(apk)], check=True)
    try:
        # Record each launch separately. The app writes its own report on completion.
        def trial(serial):
            args = ["--ei", "jobs", "1"] if serial else []
            sp.run([*adb, "shell", "am", "start", "-S", "-W", "-n", ANDROID + "/.MainActivity",
                    "--ez", "selfTest", "true", *args], check=True, timeout=60)
            pid = output(*adb, "shell", "pidof", ANDROID)
            require(pid.isdigit(), "App did not start")
            log = out / ("serial.log" if serial else "app.log")
            screen = out / ("serial.png" if serial else "screen.png")
            path = out / ("serial.json" if serial else "catalog.json")

            def completed():
                logs = output(*adb, "logcat", "-d", "--pid=" + pid, "-v", "raw", "OrbitLab:I", "*:S")
                log.write_text(logs + "\n")
                result = next((line for line in logs.splitlines() if line.startswith("ORBIT_LAB_RESULT ")), None)
                if result and ("status=FAIL" in result or "ORBIT_SUITE_EXPORTED" in logs):
                    return result

            try:
                line = wait_for(completed)
            finally:
                screen.write_bytes(sp.check_output([*adb, "exec-out", "screencap", "-p"], timeout=25))
            report = dict(pair.split("=", 1) for pair in line.split() if "=" in pair)
            require(report.get("status") == "PASS", line)
            path.write_bytes(sp.check_output([*adb, "exec-out", "run-as", ANDROID,
                                              "cat", "files/orbit-results.json"], timeout=25))
            states = check_catalog(path)
            require(states.get("N07") == "pass", "Missing native Android TLS checks")
            check_parallel(path, serial=serial)
            graphics = check_rendered_catalog(path, windows=False, images=True, android=True)
            require(all(int(report[key]) == graphics[key] for key in ("passed", "failed", "untested", "frames"))
                    and all(abs(float(report[key]) - graphics[key]) <= .0051
                            for key in ("elapsed", "fps", "medianMs", "p95Ms"))
                    and all(report[key] == "1" for key in graphics["checks"]),
                    "Android log and export disagree")
            return pid, states, dict(graphics, status="PASS", execution="Android emulator")

        pid, states, report = trial(False)
        other, serial_states, _ = trial(True)
        require(pid != other and states == serial_states, "Serial Android launch or outcomes differ")
        android_interactions(adb, out)
        return report
    finally:
        sp.run([*adb, "uninstall", ANDROID], check=True)


def ios_test(app, device, out):
    sim = ["xcrun", "simctl"]
    require(sp.run([*sim, "get_app_container", device, IOS], capture_output=True).returncode,
            "Use an empty simulator without Orbit Lab")
    sp.run([*sim, "install", device, str(app)], check=True)
    try:
        sp.run([*sim, "launch", device, IOS, "--self-test"], check=True)
        container = Path(output(*sim, "get_app_container", device, IOS, "data"))
        path = container / "Documents/orbit-results.json"
        report = wait_for(lambda: json.loads(path.read_text()) if path.is_file() else None)
        require(report["execution"] == "iOS Simulator", "Unexpected iOS runtime")
        time.sleep(1)
        sp.run([*sim, "io", device, "screenshot", str(out / "screen.png")], check=True)
        return report
    finally:
        sp.run([*sim, "uninstall", device, IOS], check=True)


def compile_desktop(project, out):
    build = project.parent / "build"
    configure = ["cmake", "-S", project, "-B", build, "-DCMAKE_BUILD_TYPE=Release"]
    if os.name == "nt":
        profile = Path(__file__).with_name("orbit_msvc.cmake").resolve()
        configure.append(f"-DCMAKE_PROJECT_OrbitLab_INCLUDE:FILEPATH={profile.as_posix()}")
    sp.run(configure, cwd=project, check=True)
    sp.run(["cmake", "--build", build, "--config", "Release", "--parallel", "3"], cwd=project, check=True)
    if (build / "orbit-toolchain.txt").is_file():
        shutil.copyfile(build / "orbit-toolchain.txt", out / "toolchain.txt")
        for stem in ("orbit", "orbit_extension"):
            for path in build.rglob(stem + ".map"):
                shutil.copyfile(path, out / path.name)
    executable = "orbit.exe" if os.name == "nt" else "orbit"
    app = out / "app"
    app.mkdir()
    shutil.copy2(build / executable, app / executable)
    shutil.copy2(build / orbit_extension.library(platform.system()), app)
    shutil.copytree(build / "assets", app / "assets")
    if platform.system() in ("Linux", "Windows"):
        image = inspect_native(app / executable)
        (out / "native.json").write_text(json.dumps(image, indent=2) + "\n")
    if os.name == "nt":
        # Hash the actual directory to avoid publishing a local account name.
        record = dict(root_sha256=sha256(str(project.parent.resolve()).encode()).hexdigest(),
                      job=os.environ.get("GITHUB_JOB"), run=os.environ.get("GITHUB_RUN_ID"),
                      revision=os.environ.get("GITHUB_SHA"), attempt=os.environ.get("GITHUB_RUN_ATTEMPT"))
        (out / "workspace.json").write_text(json.dumps(record, indent=2) + "\n")
    return build, app, executable


NATIVE_CONTROLS = {
    "ipc": b"4 workers, 128 frames, 8 rejected controls and recovery verified",
    "mailbox": (b"100 cycles, 500 drains, 1024 normal, 769 after producer cancellation, "
                b"stop, exception, wrong receipt and recovery verified"),
}


def check_native_log(folder, name):
    # CTest versions differ in line wrapping and whether zero failures are printed.
    log = (folder / (name + ".log")).read_bytes().splitlines()
    controls = [line.split(b":", 1)[0] for line in log if line.endswith(b": " + NATIVE_CONTROLS[name])]
    pattern = rb"^1/1 Test #(\d+): orbit_" + name.encode() + rb"_test +\.+\s+Passed\b"
    passed = re.findall(pattern, b"\n".join(log), re.M)
    summaries = [line for line in log if b"% tests passed" in line]
    require(len(controls) == 1 and controls == passed and summaries in (
        [b"100% tests passed out of 1"], [b"100% tests passed, 0 tests failed out of 1"]),
        f"Missing {name.upper()} controls")


def desktop_test(project, out):
    build, app, executable = compile_desktop(project, out)
    ctest = ["ctest", "--test-dir", build, "-C", "Release"]
    sp.run([*ctest, "--output-on-failure", "-E", "^orbit_(ipc|mailbox)_test$"], check=True)
    for name in NATIVE_CONTROLS:
        sp.run([*ctest, "-V", "-R", f"^orbit_{name}_test$", "--no-tests=error",
                "--output-log", out / (name + ".log")], check=True, timeout=150)
        check_native_log(out, name)
    peer = build / ("orbit_transport_test.exe" if os.name == "nt" else "orbit_transport_test")
    client = out / peer.name
    shutil.copy2(peer, client)
    for name, result in (("http", orbit_transport.http_controls(client)),
                         ("streaming", orbit_transport.streaming_controls(client, os.name == "nt"))):
        result["client_sha256"] = sha256(client.read_bytes()).hexdigest()
        result["application_sha256"] = sha256((app / executable).read_bytes()).hexdigest()
        (out / (name + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    tls = orbit_transport.tls_controls(client)
    if platform.system() in ("Linux", "Windows"):
        tls["client"] = inspect_native(client)
        tls["application_sha256"] = sha256((build / ("orbit.exe" if os.name == "nt" else "orbit")).read_bytes()).hexdigest()
    (out / "tls.json").write_text(json.dumps(tls, indent=2) + "\n")
    if os.environ.get("ORBIT_REQUIRE_TLS_PEER") == "1":
        require(tls["status"] == "pass", "Missing independent TLS peer")
    observe(build / ("orbit_database_test.exe" if os.name == "nt" else "orbit_database_test"),
            out / "database")
    # Hosted Windows runners need a temporary software driver. Keep it out of the app.
    with tempfile.TemporaryDirectory(prefix="Launch Orbit ") as folder:
        relocated = Path(folder) / "app"
        shutil.copytree(app, relocated)
        if os.name == "nt" and os.environ.get("ORBIT_TEST_MESA"):
            shutil.copyfile(os.environ["ORBIT_TEST_MESA"], relocated / "opengl32.dll")
        orbit_extension.exercise(project, build, relocated, executable, out / "extension")
        orbit_children.exercise(relocated / executable, out / "children.json")
        sp.run([relocated / executable, "--check", "--report", out / "report.json"],
               cwd=folder, stdin=sp.DEVNULL, check=True, timeout=120)
        # Windows ARM64 exposed a half-close failure only during the complete
        # parallel catalog. Preserve every run, even if the first one fails.
        launches = []
        for index in range(6 if os.name == "nt" else 1):
            name = f"repeat-{index}" if index else "catalog"
            path = out / (name + ".json")
            graphics = out / ("graphics" if name == "catalog" else name + "-graphics")
            trial = sp.run([relocated / executable, "--suite", "full", "--seed", "42",
                            "--report", path, "--evidence", graphics],
                           cwd=folder, stdin=sp.DEVNULL, timeout=120)
            launches.append((path, trial.returncode))
        serial = out / "serial.json"
        baseline = sp.run([relocated / executable, "--suite", "full", "--jobs", "1",
                           "--seed", "42", "--report", serial],
                          cwd=folder, stdin=sp.DEVNULL, timeout=120)
        automatic = None
        for path, code in launches:
            states = check_catalog(path, code)
            if automatic is None:
                automatic = states
            require(states == automatic, f"Parallel case outcomes changed in {path}")
            for case in ("N07", "P01", "P02"):
                require(states.get(case) == "pass", f"Missing desktop {case} check")
            check_rendered_catalog(path, images=True)
            check_parallel(path)
        require(check_catalog(serial, baseline.returncode) == automatic,
                "Serial and parallel case outcomes differ")
        check_parallel(serial, serial=True)
        check_rendered_catalog(serial, images=True)
    report = json.loads((out / "report.json").read_text())
    require(report["status"] == "PASS", "Desktop trial failed")
    check_graphics(report)
    return report


def build(root, target, out, device, pin):
    out.mkdir(parents=True, exist_ok=False)
    sources = reviewed_sources(root, pin, out)
    write_json(out / "sources.json", sources)
    host = {"system": platform.system(), "machine": platform.machine(), "kernel": platform.release(),
            "target": target, "device_type": "virtual" if device else "host"}
    (out / "environment.json").write_text(json.dumps(host, indent=2) + "\n")
    project = root / target
    if target == "desktop":
        report = desktop_test(project, out)
    elif target == "android":
        tasks = [":app:assembleDebug"]
        if device:
            tasks.append(":app:assembleDebugAndroidTest")
        tools = Path(__file__).resolve().parent
        sp.run(["gradle", "--no-daemon", "--init-script", tools / "orbit_android.gradle",
                f"-PorbitCmakeProfile={tools / 'orbit_android.cmake'}", *tasks], cwd=project, check=True)
        apk = out / "OrbitLab-debug.apk"
        shutil.copyfile(project / "app/build/outputs/apk/debug/app-debug.apk", apk)
        check_apk(apk)
        orbit_extension.check_android(apk)
        sp.run(["apksigner", "verify", "--verbose", "--print-certs", str(apk)], check=True)
        if device:
            tests = list((project / "app/build/outputs/apk/androidTest/debug").glob("*.apk"))
            require(len(tests) == 1, "Expected one instrumentation APK")
            shutil.copyfile(tests[0], out / "OrbitLab-controls.apk")
            sp.run(["apksigner", "verify", str(out / "OrbitLab-controls.apk")], check=True)
            report = android_test(apk, device, out)
    else:
        for sdk, name in (("iphoneos", "iOS"), ("iphonesimulator", "iOS Simulator")):
            if sdk == "iphonesimulator" and not device:
                continue
            with tempfile.TemporaryDirectory() as derived:
                sp.run(["xcodebuild", "-project", "OrbitLab.xcodeproj", "-scheme", "OrbitLab",
                        "-configuration", "Debug", "-sdk", sdk, "-destination",
                        "generic/platform=" + name, "-derivedDataPath", derived,
                        "CODE_SIGNING_ALLOWED=NO", "build"], cwd=project, check=True)
                app = Path(derived) / "Build/Products" / ("Debug-" + sdk) / "OrbitLab.app"
                binary = app / "OrbitLab"
                sp.run(["xcrun", "lipo", binary, "-verify_arch", "arm64"], check=True)
                info = output("xcrun", "vtool", "-arch", "arm64", "-show-build", binary)
                (out / (sdk + ".txt")).write_text(info + "\n")
                marker = "IOS" if sdk == "iphoneos" else "IOSSIMULATOR"
                require(any(s.split() == ["platform", marker] for s in info.splitlines()),
                        f"Unexpected Mach-O platform for {sdk}")
                if sdk == "iphoneos":
                    shutil.copytree(app, out / "OrbitLab-unsigned.app")
                else:
                    report = ios_test(app, device, out)
    if device or target == "desktop":
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        check_trial(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["desktop", "android", "ios"])
    parser.add_argument("out", type=Path, help="New output directory")
    parser.add_argument("--ewiz", default="ewiz")
    parser.add_argument("--device", help="Run on an empty test emulator or simulator")
    parser.add_argument("--package", type=Path, help="Build a reviewed package instead of comparing")
    parser.add_argument("--sha256", help="Expected digest from a trusted source")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--stage-at", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    out = args.out.resolve()
    if args.device and args.target == "desktop":
        parser.error("--device is for Android and iOS only")
    if args.worker:
        require(args.sha256 and not args.package, "Expected the reviewed source digest for the build worker")
        root = Path.cwd()
        if args.stage_at:
            stage_project(root, args.stage_at)
            root = args.stage_at
        build(root, args.target, out, args.device, args.sha256)
        return
    if bool(args.package) != bool(args.sha256):
        parser.error("--package and --sha256 must be used together")
    require(not out.is_relative_to(SOURCE), "Keep output outside the application sources")
    out.mkdir(parents=True, exist_ok=False)
    fixed = args.target == "desktop" and os.name == "nt" and not args.package
    with build_workspace(out, fixed) as tmp:
        if args.package:
            package, digest = args.package.resolve(), args.sha256
        else:
            # A normal build in an unrelated directory must succeed before packing.
            digest = pinned()
            before = reviewed_sources(SOURCE, digest)
            clean = tmp / "normal source"
            stage_project(SOURCE, clean)
            build(clean, args.target, out / "direct", args.device, digest)
            package = out / "Orbit-cpp.ewz"
            sp.run([args.ewiz, "lab", "pack-project", SOURCE, package], check=True)
            verify_archive(package, before, digest)
        worker = [sys.executable, str(Path(__file__).resolve()), args.target,
                  str(out / "packaged"), "--worker", "--sha256", digest]
        if fixed:
            # MSVC uses absolute paths in unnamed namespace identities. Reuse
            # only the spelling of this private path, never its contents.
            shutil.rmtree(clean)
            worker.extend(["--stage-at", str(clean)])
        if args.device:
            worker.extend(["--device", args.device])
        recipe = tmp / "build.json"
        recipe.write_text(json.dumps({"build": [], "run": worker}))
        sp.run([args.ewiz, "lab", "run-project", package, "--sha256", digest,
                "--recipe", recipe], check=True)
        if not args.package:
            for variant in ("direct", "packaged"):
                require(json.loads((out / variant / "sources.json").read_text()) == before,
                        "Source inventory changed")
            require(fingerprint(SOURCE) == before, "Build modified the original projects")
            if args.target == "android":
                compare_android_libraries(out)
            if args.device or args.target == "desktop":
                a, b = [json.loads((out / v / "report.json").read_text())
                        for v in ("direct", "packaged")]
                for k in ("passed", "failed", "untested"):
                    require(a[k] == b[k], f"Results differ for {k}")
                if args.target != "ios":
                    normal, rebuilt = [check_catalog(out / v / "catalog.json")
                                       for v in ("direct", "packaged")]
                    comparison_summary(out, digest, normal, rebuilt)
                    require(normal == rebuilt, f"Different case outcomes: "
                            f"{[k for k in IDS if normal[k] != rebuilt[k]]}")
        (out / "sha256.txt").write_text(f"{digest}  {package.name}\n")


if __name__ == "__main__":
    main()
