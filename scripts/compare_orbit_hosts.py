"""Audit downloaded Orbit CI artifacts without running any downloaded code.

Use a checkout at the reviewed revision. Download its five non-Apple artifacts
with gh run download RUN_ID --dir DIR, then run this script with DIR OUTPUT.
OUTPUT must be new. A successful comparison still needs release review.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from orbit import check_native_log, ROOT, android_library_record, check_apk, check_catalog, check_image_formats, check_parallel, check_rendered_catalog, check_graphics, fingerprint, require
from orbit_database import verify_recovery
import orbit_android_tls
import orbit_children
import orbit_extension
import orbit_install
import orbit_repro
import orbit_scaling
import orbit_terminal
import orbit_tui
import verify_orbit_tui_workers
import orbit_transport
from orbit_build_checks import digest, native_target, verify_archive
from orbit_interaction import has_focus, record, value_image
from qualify_orbit import IDS, pinned, unique

HOSTS = ("linux-x64", "linux-arm64", "windows-x64", "windows-arm64", "android")


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def inspect_http(folder, host, application):
    windows = host.startswith("windows")
    client = folder / ("orbit_transport_test.exe" if windows else "orbit_transport_test")
    good = "N09 pass " + orbit_transport.HTTP_RESULT
    require(read(folder / "http.json") == {
        "valid": good, "recovery": good,
        "rejected": {key: "N09 fail " + why for key, why in orbit_transport.HTTP_FAILURES.items()},
        "client_sha256": digest(client), "application_sha256": application,
    }, "Invalid HTTP peer evidence")
    if windows:
        require(digest(folder / "app/assets/zlib-LICENSE") ==
                "e32ff4e00d9d94930537635291da39e7e612703334bf6fde8c7f1686fe8a45a2",
                "Wrong bundled zlib notice")


def inspect_streaming(folder, host, application):
    windows = host.startswith("windows")
    client = folder / ("orbit_transport_test.exe" if windows else "orbit_transport_test")
    require(native_target(client.read_bytes()) == host, "Incorrect streaming client target")
    check_native_log(folder, "ipc")
    require(read(folder / "streaming.json") == {
        "valid": "N10 pass " + orbit_transport.streaming_result(windows),
        "invalid": "N10 fail Wrong continuation",
        "client_sha256": digest(client), "application_sha256": application,
    }, "Invalid streaming peer evidence")


def inspect_side(folder, host, sources):
    require(read(folder / "sources.json") == sources, "Wrong source inventory")
    report = read(folder / "report.json")
    require(report["status"] == "PASS", "Smoke checks did not pass")
    check_graphics(report)
    environment = read(folder / "environment.json")
    if host == "android":
        require(environment["device_type"] == "virtual" and environment["target"] == "android",
                "Expected Android emulator evidence")
        file = folder / "OrbitLab-debug.apk"
        check_apk(file)
        orbit_extension.check_android(file)
    else:
        verify_recovery(folder / "database")
        cpu = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64", "arm64": "arm64"}
        machine = cpu.get(environment["machine"].lower(), "unknown")
        require(environment["system"].lower() + "-" + machine == host
                and environment["target"] == "desktop", "Unexpected desktop host")
        file = folder / "app" / ("orbit.exe" if host.startswith("windows") else "orbit")
        orbit_extension.verify(folder / "extension", file, environment["system"])
        inspect_http(folder, host, digest(file))
        inspect_streaming(folder, host, digest(file))
        check_native_log(folder, "mailbox")
        require(native_target(file.read_bytes()) == host, "Incorrect machine code")
        require(read(folder / "native.json") == dict(name=file.name, sha256=digest(file), target=host),
                "Recorded native executable identity changed")
    path, baseline = folder / "catalog.json", folder / "serial.json"
    statuses = check_catalog(path)
    require(check_catalog(baseline) == statuses, "Serial and parallel results differ")
    schedule = dict(auto=check_parallel(path), serial=check_parallel(baseline, serial=True))
    graphics = check_rendered_catalog(path, windows=host.startswith("windows"), android=host == "android")
    check_rendered_catalog(baseline, windows=host.startswith("windows"), android=host == "android")
    if host == "android":
        require(all(report.get(k) == v for k, v in graphics.items()), "Android trial and export differ")
    return dict(binary_sha256=digest(file), environment=environment, frames=int(report["frames"]),
                fps=float(report["fps"]), p95_ms=float(report["p95Ms"]),
                renderer=report.get("renderer"), cases=statuses, schedule=schedule,
                http_peer_rejections=None if host == "android" else len(orbit_transport.HTTP_FAILURES))


def inspect_input(folder, host, side, binary):
    """Check independent event traces without changing any in-app case results."""
    if host == "android":
        pids = set()
        for phase in ("controls", "reopen"):
            path = folder / side
            lines = (path / (phase + ".log")).read_text().splitlines()
            pid = [line.split("=")[-1] for line in lines if line.startswith("INSTRUMENTATION_RESULT: pid=")]
            steps = [line.split("=", 1)[1] for line in lines if line.startswith("INSTRUMENTATION_RESULT: steps=")]
            require(len(pid) == 1 and pid[0].isdigit() and int(pid[0]) > 0 and int(pid[0]) not in pids,
                    "Expected a new Android process")
            pids.add(int(pid[0]))
            require(f"INSTRUMENTATION_RESULT: orbit={phase} passed" in lines
                    and lines[-1] == "INSTRUMENTATION_CODE: -1" and len(steps) == 1
                    and steps[0].endswith("Tally   2 / 999 | closed")
                    and (phase == "reopen" or "measuring | tap Add | Tally   2 / 999 | KEYCODE_T | cancelled" in steps[0]),
                    "Android interaction evidence is incomplete")
            check_image(path / (phase + ".png"))
        return "Android emulator input, cancellation and reopen"

    path = folder / (side + "-interaction")
    trace = read(path / "interaction.json")
    require(trace["status"] == "pass" and trace["binary_sha256"] == binary, "Wrong interaction build or result")
    if host.startswith("windows"):
        expected = [("click Add", 1), ("Enter on Add", 2), ("Tab, Space on Undo", 1),
                    ("click Reset", 0), ("Right", 1), ("click Undo", 0), ("Right again", 1),
                    ("R", 0), ("prepare reopen", 1), ("Right after reopen", 2), ("Left", 1)]
        require(trace["physical_input"] is False
                and [(s["action"], s["expected"]) for s in trace["steps"]] == expected
                and all(s["actual_hex"] == record(s["expected"]).hex() for s in trace["steps"]),
                "Missing Windows action or wrong saved tally")
        return "Windows messages, focus and reopen"
    steps = trace["steps"]
    names = [s["name"] for s in steps]
    require(names == ("initial tab-add enter-add click-add click-undo click-reset key-add key-undo "
                      "second-add key-reset reverse-tab forward-tab prepare-reopen isolated-zero "
                      "isolated-one isolated-two focus-restored reopened tab-again space-add during-run "
                      "bad-save-start bad-save-change").split(), "Incomplete Linux input sequence")
    pixels = {}
    for step in steps:
        name, count, focus = step["name"], step["expected_count"], step["focus"]
        image = check_image(path / (name + ".png"))
        require(image.size == (1120, 760) and (focus is None or has_focus(image, focus)),
                f"Missing focus ring at {name}")
        actual = sha256(value_image(image)).hexdigest()
        require(step["tally_pixels_sha256"] == actual == pixels.setdefault(count, actual),
                f"Tally image changed at {name}")
        if name.startswith("isolated-"):
            require(step["save_hex"] == record(1).hex(), "Second window changed the saved count")
        elif name.startswith("bad-save-"):
            require(step["save_hex"] == "0200018bc23deb", "Damaged save changed")
        elif name not in ("initial", "tab-add"):
            require(step["save_hex"] == record(count).hex(), f"Wrong saved tally at {name}")
    require(set(pixels) == {0, 1, 2} and len(set(pixels.values())) == 3, "Missing distinct tallies")
    for phase in ("cancelled", "in-progress"):
        data = read(path / (phase + ".json"))
        rows = data["cases"]
        require([r["id"] for r in rows] == IDS and data["running"] is (phase == "in-progress"),
                f"Invalid {phase} export")
        states = {r["id"]: r["status"] for r in rows}
        require("fail" not in states.values() and ("cancelled" in states.values()
                if phase == "cancelled" else states["G04"] == "pending"), f"Unexpected {phase} status")
    restarted = check_catalog(path / "restarted.json")
    require(all(restarted[i] == "pass" for i in ("G01", "G02", "G03", "G04", "G06")), "Incomplete rerun")
    inspect_presses(folder / (side + "-presses"), binary, pixels)
    inspect_recovery(folder / (side + "-recovery"), binary, pixels)
    return "Private X display, focus, migration, interrupted saves, cancellation, export and restart"


def inspect_presses(path, binary, pixels):
    data = read(path / "presses.json")
    expected = [("single", [0], 1, 0), ("double", [0, 0, 1], 2, 3),
                ("ordered", [0, 2, 0], 1, 0), ("undo", [1], 0, 1)]
    require(data["binary_sha256"] == binary and data["status"] == "pass"
            and len(data["steps"]) == len(expected), "Missing queued press results")
    for step, (name, buttons, current, previous) in zip(data["steps"], expected):
        frame = check_image(path / (name + ".png"))
        require(step["name"] == name and step["buttons"] == buttons and step["expected"] == current
                and step["saved"] == record(current).hex() and step["previous"] == record(previous).hex()
                and frame.size == (1120, 760)
                and sha256(value_image(frame)).hexdigest() == step["pixels"] == pixels[current],
                f"Invalid queued press result {name}")


def inspect_recovery(path, binary, pixels):
    data = read(path / "tally-recovery.json")
    require(data["binary_sha256"] == binary and data["status"] == "pass"
            and data["writer_signal"] == "SIGXFSZ" and data["interrupted_hex"] == record(2)[:3].hex()
            and data["abandoned_staging_files"] == 0, "Missing interruption or recovery evidence")
    legacy = bytes([1, 0, 1])
    expected = [("migrated", 1, 1, legacy), ("reopen", 1, 1, legacy),
                ("saved", 2, 2, record(1)), ("denied", 3, 2, record(1)),
                ("after-denial", 2, 2, record(1)), ("after-interrupt", 2, 2, record(1)),
                ("retry", 3, 3, record(2)), ("recovered", 3, 3, record(2))]
    require(len(data["steps"]) == len(expected), "Missing restart step")
    for step, (name, visible, stored, backup) in zip(data["steps"], expected):
        frame = check_image(path / (name + ".png"))
        marker = (255, 209, 111) in frame.crop((739, 126, 834, 144)).getdata()
        value = sha256(value_image(frame)).hexdigest()
        require(step["name"] == name and step["visible"] == visible and frame.size == (1120, 760)
                and value == step["pixels"] == pixels.setdefault(visible, value)
                and step["unsaved"] is marker and marker == (name == "denied")
                and step["current"] == record(stored).hex() and step["backup"] == backup.hex(),
                f"Invalid recovery step {name}")
    require(len(set(pixels.values())) == 4, "Expected four distinct tally images")


def check_image(path):
    from PIL import Image
    with Image.open(path) as image:
        require(image.format == "PNG" and path.stat().st_size > 5000 and max(image.size) <= 4096,
                f"Invalid interaction image in {path}")
        return image.convert("RGB")


def inspect_tls(folder, host, application):
    report = read(folder / "tls.json")
    require(report.get("status") == "pass" and report.get("application_sha256") == application,
            "Missing TLS controls or wrong application")
    if host == "android":
        orbit_android_tls.verify(folder, report)
    else:
        client = folder / ("orbit_transport_test.exe" if host.startswith("windows") else "orbit_transport_test")
        require(native_target(client.read_bytes()) == host and
                report["client"] == dict(name=client.name, target=host, sha256=digest(client)),
                "Incorrect TLS client")
    reference, native = report["checks"], report["native_checks"]
    require(len(reference) == len(native) == 8, "Incomplete TLS matrix")
    for index, (ref, cpp) in enumerate(zip(reference, native)):
        mode = index % 4
        label = ("intended", "expired", "unknown CA", "mismatch")[mode]
        expected = ("verified", "expired", "untrusted", "mismatch")[mode]
        codes = ({0}, {10}, {20, 21}, {62} if index < 4 else {64})[mode]
        intended, wrong = ("ewz.test", "wrong.test") if index < 4 else ("127.0.0.1", "127.0.0.2")
        require(ref["identity"] == intended and cpp["identity"] == (wrong if mode == 3 else intended)
                and ref["case"] == cpp["case"] == label and cpp["verdict"] == expected
                and type(ref["verify_code"]) is int and ref["verify_code"] in codes
                and (host == "android" or (type(cpp["exit"]) is int and cpp["exit"] == int(mode != 0)))
                and type(ref["requests"]) is int and type(cpp["requests"]) is int
                and ref["requests"] == cpp["requests"] == int(mode == 0),
                f"Wrong TLS outcome for {intended} {label}")
    return dict(client=report["client"], server=report["backend"], checks=8, accepted=2, rejected=6)


def compare(folder, host, sources, pin, interactions=False, installs=False, reproducible=False, tls=False, scaling=False, children=False, terminal=False, images=False, android_libraries=False, preflight=False):
    identity = verify_archive(folder / "Orbit-cpp.ewz", sources, pin)
    sides = {side: inspect_side(folder / side, host, sources) for side in ("direct", "packaged")}
    normal, rebuilt = [side["cases"] for side in sides.values()]
    require(normal == rebuilt, f"{host} mismatches {[i for i in IDS if normal[i] != rebuilt[i]]}")
    if preflight:
        for name, result in sides.items():
            require(read(folder / name / "preflight.json") == identity,
                    f"Pre-build identity differs from archive on {host} {name}")
            result["preflight"] = identity
    if images:
        for name, result in sides.items():
            for mode in ("serial", "catalog"):
                result["image_formats"] = check_image_formats(read(folder / name / (mode + ".json"))["cases"])
    if children and host != "android":
        require(normal["P01"] == normal["P02"] == "pass", "Missing native desktop child results")
        for name, result in sides.items():
            result["children"] = orbit_children.verify(folder / name / "children.json", result["binary_sha256"])
    if scaling and host != "android":
        binaries = {name: read(folder / name / "native.json") for name in sides}
        cpus = sides["direct"]["schedule"]["auto"]["logical_cpus"]
        require(sides["packaged"]["schedule"]["auto"]["logical_cpus"] == cpus, "Different CPU limits")
        summary = orbit_scaling.verify(folder / "scaling", binaries, cpus)
        require(summary == read(folder / "scaling/summary.json"), "CPU measurements and summary differ")
        for name, result in sides.items():
            result["scaling"] = summary[name]
    if tls:
        require(normal["N07"] == "pass", f"{host} native HTTPS check did not pass")
        for name, result in sides.items():
            result["tls"] = inspect_tls(folder / name, host, result["binary_sha256"])
    if interactions:
        for name, result in sides.items():
            result["input"] = inspect_input(folder, host, name, result["binary_sha256"])
    if installs and host != "android":
        for name, result in sides.items():
            result["installation"] = orbit_install.verify(folder / (name + "-install"), folder / name, host, pin)
    if terminal and host != "android":
        for name, result in sides.items():
            runner = read(folder / (name + "-install") / "results.json")["runner"]
            require(isinstance(runner, str) and len(runner) == 64, "Wrong terminal runner identity")
            result["terminal"] = orbit_terminal.verify(folder / name / "terminal",
                read(folder / name / "native.json"), pin, runner)
            result["tui"] = orbit_tui.replay(folder / name / "terminal/tui.json",
                read(folder / name / "native.json"), pin, runner)
        require(sides["direct"]["tui"] == sides["packaged"]["tui"], "Desktop TUI summaries differ")
        require(runner == read(folder / "direct-install/results.json")["runner"], "Different terminal runners")
        if host.startswith("linux-"):
            apps = {name: folder / name / "app/orbit" for name in sides}
            sessions = verify_orbit_tui_workers.replay(folder / "tui-workers", apps)
            for result in sides.values():
                result["tui_workers"] = sessions
    if android_libraries and host == "android":
        evidence = android_library_record(folder)
        require(not evidence["different"] and evidence == read(folder / "native-libraries.json"),
                "Android library digests differ or do not match the two APKs")
        for name, result in sides.items():
            result["android_libraries"] = evidence[name]
    if reproducible and host != "android":
        count = orbit_repro.verify(folder, pin)
        for result in sides.values():
            result["identical_files"] = count
    return sides


def summarize(results, pin):
    lines = ["# Orbit Lab desktop and emulator comparison", "", f"Source EWZ `{pin}`", "",
             "All counts refer to the in-app catalog. Each row has matching ordinary and EWZ outcomes.",
             "External controls and release decisions are separate. Apple hardware and an Android phone remain open.",
             "", "| Host | Pass | Blocked | Pending | Fail | Cancelled |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for host, sides in results.items():
        counts = Counter(sides["direct"]["cases"].values())
        label = "Android emulator" if host == "android" else host
        values = [str(counts[k]) for k in ("pass", "blocked", "pending", "fail", "cancelled")]
        lines.append("| " + " | ".join([label, *values]) + " |")
    if results and all("preflight" in s["direct"] for s in results.values()):
        proof = next(iter(results.values()))["direct"]["preflight"]
        lines += ["", "## Source identity", "",
                  f"Both pre-build checks on each host matched {proof['files']} source files, "
                  f"the manifest and the complete {proof['bytes']:,}-byte EWZ."]
    if any(s["direct"].get("http_peer_rejections") for s in results.values()):
        lines += ["", "## HTTP responses", "",
                  f"Each desktop build accepted a valid response, rejected {len(orbit_transport.HTTP_FAILURES)} "
                  "incorrect responses and accepted the valid response again. The independent peer varied the chunk "
                  "boundaries and compression. Android ran the in-app exchange only."]
    if any("tls" in s["direct"] for s in results.values()):
        lines += ["", "## HTTPS trust", "",
                  "Each desktop and emulator client made two valid requests. Expired, untrusted and mismatched certificates "
                  "for DNS and IP produced six rejections with no HTTP requests. Both builds used an independent "
                  "server. Android ran the installed debug library through instrumentation."]
    if any("identical_files" in s["direct"] for s in results.values()):
        lines += ["", "## Desktop reproducibility", "",
                  "The comparison covers every application file before signing. It includes headers and timestamps.", ""]
        for host, sides in results.items():
            if "identical_files" in sides["direct"]:
                lines.append(f"- {host} reproduced all {sides['direct']['identical_files']} files byte for byte.")
    if any("installation" in s["direct"] for s in results.values()):
        lines += ["", "## Signed desktop installation", "",
                  "Both builds passed install, repair, upgrade, manual rollback and removal in disposable profiles.",
                  "These local test keys and file transfers cover neither public signing nor network delivery.", "",
                  "| Host | Build | Commands | Expected failures | Forced partial write |",
                  "| --- | --- | ---: | ---: | --- |"]
        for host, sides in results.items():
            for side, result in sides.items():
                if evidence := result.get("installation"):
                    partial = "Passed" if evidence["partial_write"] else "Untested"
                    lines.append(f"| {host} | {side} | {evidence['commands']} | {evidence['rejected']} | {partial} |")
    if any(s["direct"].get("schedule") for s in results.values()):
        lines += ["", "## Background scheduling", "",
                  "Peak measures overlapping tasks. Times exclude the rendering trial and vary with host load.", "",
                  "| Host | Build | Logical CPUs | Workers | Peak | Batches | Auto ms | Serial ms |",
                  "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for host, sides in results.items():
            for side, result in sides.items():
                scheduling = result["schedule"]
                auto = scheduling["auto"]
                serial = f"{scheduling['serial']['elapsed_us']/1000:.2f}" if "serial" in scheduling else "Not run"
                lines.append(f"| {host} | {side} | {auto['logical_cpus']} | {auto['workers']} | "
                             f"{auto['peak_tasks']} | {auto['batches']} | {auto['elapsed_us']/1000:.2f} | {serial} |")
    if "android_libraries" in results.get("android", {}).get("direct", {}):
        lines += ["", "## Android native libraries", "",
                  "The ARM64 and x86-64 native libraries matched byte for byte between both debug APKs. "
                  "Only the emulator architecture ran. APK signatures and ZIP metadata are outside this comparison."]
    if any("image_formats" in sides["direct"] for sides in results.values()):
        lines += ["", "## Image formats", "",
                  "Both builds and both schedules matched six pixel signatures, sRGB intent, "
                  "the Orbit label, GIF frame delays and 466 rejected inputs on every selected host."]
    if any("children" in sides["direct"] for sides in results.values()):
        lines += ["", "## Desktop process checks", "",
                  "Both builds on each desktop passed P01 and P02. The independent driver observed four "
                  "live counters together and verified six rejection cases per build, including incomplete "
                  "commands and embedded zero bytes. Mobile targets still need their own process evidence."]
    if any("terminal" in sides["direct"] for sides in results.values()):
        lines += ["", "## Desktop terminal contract", "",
                  "Both native builds and their EWZ launches preserved relative Unicode paths, binary pipes, "
                  "EOF, errors and exit codes. Private terminals verified Ctrl+C and refusal to transform "
                  "binary data on interactive input or output. The terminal UI handled keyboard navigation, "
                  "resize, cancellation and export. The controller checked restoration after normal and forced "
                  "exit. The application leaves P05 and P06 to its caller."]
    for host, sides in results.items():
        trial = sides["direct"].get("tui_workers")
        if trial:
            groups = ", ".join(trial["masks"])
            lines += ["", f"On {host}, {trial['sessions']} sessions agreed across {trial['cases']} cases "
                      f"under the available CPU masks ({groups}). Up to {trial['peak_sessions']} terminal trials "
                      "overlapped. Session overlap alone cannot establish CPU utilization."]
    if any("scaling" in sides["direct"] for sides in results.values()):
        lines += ["", "## CPU workload", "",
                  "Median launch-to-exit time across eight runs per mode, after one warm-up. "
                  "Both modes also run a four-producer queue after the CPU batches. "
                  "Batch and queue medians cover separate intervals in milliseconds. "
                  "CPU/wall divides total process CPU time by total elapsed time. "
                  "Timer resolution and host load affect short runs.", "",
                  "| Host | Build | Workers | Serial ms | Auto ms | Serial batches | Auto batches | "
                  "Serial queue | Auto queue | Serial CPU/wall | Auto CPU/wall |",
                  "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for host, sides in results.items():
            for side, result in sides.items():
                if scaling := result.get("scaling"):
                    serial, auto = scaling["serial"], scaling["auto"]
                    lines.append(f"| {host} | {side} | {auto['workers']} | {serial['median_ms']} | "
                                 f"{auto['median_ms']} | {serial['batches_ms']} | {auto['batches_ms']} | "
                                 f"{serial['queue_ms']} | {auto['queue_ms']} | "
                                 f"{serial['cpu_per_wall']} | {auto['cpu_per_wall']} |")
    lines += ["", "## External input checks", "",
              "Each entry covers both builds. Physical device input still requires review.", ""]
    for host, sides in results.items():
        lines.append(f"- {host} — {sides['direct'].get('input', 'Not audited')}")
    lines += ["", "## Case outcomes", "", "| Case | " + " | ".join(results) + " |",
              "| --- |" + " --- |" * len(results)]
    for case in IDS:
        states = [sides["direct"]["cases"][case] for sides in results.values()]
        lines.append("| " + " | ".join([case, *states]) + " |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--interactions", action="store_true", help="Require external input evidence on all five hosts")
    parser.add_argument("--installs", action="store_true", help="Require desktop installation and rollback evidence")
    parser.add_argument("--reproducible", action="store_true", help="Require byte-identical desktop builds")
    parser.add_argument("--tls", action="store_true", help="Require N07 and independent HTTPS results on every host")
    parser.add_argument("--scaling", action="store_true", help="Require repeated desktop CPU measurements")
    parser.add_argument("--preflight", action="store_true", help="Require source identity from before each build")
    parser.add_argument("--android-libraries", action="store_true", help="Compare native bytes inside both APKs")
    parser.add_argument("--images", action="store_true", help="Verify G09 pixels, metadata and rejection counts")
    parser.add_argument("--terminal", action="store_true", help="Replay native and EWZ terminal transcripts")
    parser.add_argument("--children", action="store_true", help="Require desktop child-process and pipe checks")
    args = parser.parse_args()
    sources = fingerprint(ROOT / "tests/orbit")
    pin = pinned()
    results = {host: compare(args.artifacts / ("orbit-" + host), host, sources, pin,
                             args.interactions, args.installs, args.reproducible, args.tls, args.scaling, args.children, args.terminal, args.images, args.android_libraries, args.preflight)
               for host in HOSTS}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "hosts.json").write_text(json.dumps(dict(package_sha256=pin, hosts=results), indent=2) + "\n")
    (args.output / "hosts.md").write_text(summarize(results, pin), encoding="utf-8")
    print(args.output / "hosts.md")


if __name__ == "__main__":
    main()
