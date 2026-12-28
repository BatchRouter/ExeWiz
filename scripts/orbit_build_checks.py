"""Check the C++ source package and native build controls on Linux or Windows.

From a trusted checkout, use a fresh evidence directory and installed native tools::

    python scripts/orbit_build_checks.py --ewiz /path/to/ewiz --output /tmp/orbit-checks
    python scripts/orbit_build_checks.py --ewiz ewiz.exe --compiler cl --output C:/Temp/orbit-checks

The default candidate is git archive HEAD:tests/orbit with its committed SHA-256 pin.
For a separate reviewed export use --source DIR --sha256 DIGEST. Repeat --native FILE
to check desktop binaries in addition to the compiled core and unrelated controls.
Use a developer shell for MSVC. No dependencies are fetched. The compiler and runner
execute with your permissions. All writes go to new evidence or scratch directories.

report.json records each control, incomplete cases and command logs. Exit 0 means the
requested controls succeeded, not that every catalog row is complete. --strict returns
3 if gaps remain. Missing prerequisites also return 3. Failed controls return 1.
"""
import argparse
import copy
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import stat
import struct
import subprocess as sp
import sys
import tempfile
import time
import warnings
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_STORED, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = str(Path(__file__).resolve())
WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""
GAPS = {
    "B02": "Supply direct and packaged application binaries for this target. Live process evidence is separate.",
    "B03": "Compare normalized archive metadata and bytes across all target OSs.",
    "B05": "A missing compiler probe cannot verify clean offline provisioning or toolchain provenance.",
    "B06": "Transitive versions, licenses, loader search paths and incompatible dynamic dependencies remain open.",
    "B07": "The project runner builds in fresh directories. Incremental cache recovery and concurrent publication remain open.",
    "B08": "Check minimum hardware, SDK availability and CPU feature dispatch on real targets.",
    "B09": "Review the app extension logs separately for mixed arguments, retained callbacks and library loading.",
    "B10": "Review the app extension logs separately for generated templates, RTTI, async work and runtime exclusions.",
    "B11": "Review diagnostic remedies and test interruption during linking and publication separately.",
    "R04": "Source packages do not establish native installer notice, architecture or signature enforcement.",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def fingerprint(folder):
    files = {}
    for path in sorted(folder.rglob("*")):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), "Expected ordinary source files")
        if path.is_file():
            files[path.relative_to(folder).as_posix()] = digest(path)
    require(files, "Empty source export")
    return files


def source_identity(root):
    """Independently predict the canonical project digest before running any build scripts."""
    budget = 16 * 1024**2
    files = {}
    archive = io.BytesIO()

    def add(name, data):
        # Stored ZIP 1.0, Unix regular file, epoch timestamp, no host-dependent defaults.
        member = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
        member.create_version = member.extract_version = 10
        member.create_system = 3
        member.external_attr = 0o100644 << 16
        with package.open(member, "w") as stream:
            stream.write(data)

    def visit(path):
        info = path.lstat()
        require(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "Unexpected reparse point in source tree")
        if stat.S_ISDIR(info.st_mode):
            for child in path.iterdir():
                yield from visit(child)
        else:
            require(stat.S_ISREG(info.st_mode), "Expected ordinary source files")
            yield path.relative_to(root).as_posix()

    with ZipFile(archive, "w") as package:
        for name in sorted(visit(root)):
            require(len(files) < 1024, "Too many project files")
            with (root / name).open("rb") as stream:
                data = stream.read(budget + 1)
            budget -= len(data)
            require(budget >= 0, "Project size limit exceeded")
            files[name] = sha256(data).hexdigest()
            add("project/" + name, data)
        require(files, "Empty source export")
        manifest = json.dumps({"files": files, "format": "ewz-project-lab-1"},
                              ensure_ascii=False, separators=(",", ":")).encode()
        add("manifest.json", manifest)
    require(archive.tell() <= 16 * 1024**2, "Project archive exceeds 16 MiB")
    return files, dict(package_sha256=sha256(archive.getbuffer()).hexdigest(), bytes=archive.tell(),
                       files=len(files), manifest_sha256=sha256(manifest).hexdigest())


def reviewed_sources(root, pin, evidence=None):
    files, proof = source_identity(root)
    require(proof["package_sha256"] == pin,
            f"Source tree differs from reviewed digest: expected {pin}, got {proof['package_sha256']}")
    if evidence is not None:
        write_json(evidence / "preflight.json", proof)
    return files


def export_head(destination):
    def git(*args):
        return sp.check_output(["git", *args], cwd=ROOT, timeout=60)
    revision = git("rev-parse", "HEAD").decode().strip()
    pin, name = git("show", revision + ":tests/orbit.sha256").decode().split()
    require(name == "Orbit-cpp.ewz", "Unexpected pin filename")
    data = git("archive", "--format=zip", revision + ":tests/orbit")
    with ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(destination)
    return revision, pin


def verify_archive(path, sources, pin):
    require(digest(path) == pin, "Package differs from reviewed digest")
    with ZipFile(path) as archive:
        names = ["project/" + name for name in sorted(sources)] + ["manifest.json"]
        require(archive.namelist() == names, "Unexpected, missing, reordered or duplicate archive members")
        for entry in archive.infolist():
            require(entry.compress_type == ZIP_STORED and entry.file_size <= 16 * 1024**2,
                    "Unexpected compressed or oversized member")
        raw = archive.read("manifest.json")
        require(json.loads(raw) == {"format": "ewz-project-lab-1", "files": sources}, "Wrong project manifest")
        for name, expected in sources.items():
            require(sha256(archive.read("project/" + name)).hexdigest() == expected, f"Changed member {name}")
        return dict(package_sha256=pin, bytes=path.stat().st_size, files=len(sources),
                    manifest_sha256=sha256(raw).hexdigest())


def host_target():
    system = platform.system().lower()
    arch = platform.machine().lower()
    if WINDOWS:
        # Windows reports the guest architecture to some emulated processes.
        import ctypes
        process, native = ctypes.c_ushort(), ctypes.c_ushort()
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        if not hasattr(kernel, "IsWow64Process2"):
            raise NotImplementedError("IsWow64Process2 unavailable")
        ok = kernel.IsWow64Process2(ctypes.c_void_p(-1), ctypes.byref(process), ctypes.byref(native))
        require(ok and process.value == 0, "A native Python process is required")
        arch = {0x8664: "x64", 0xAA64: "arm64"}.get(native.value, "unknown")
    cpu = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64"}.get(arch, arch)
    if system not in ("linux", "windows") or cpu not in ("x64", "arm64"):
        raise NotImplementedError(f"No native header check for {system}-{cpu}")
    return system + "-" + cpu


def native_target(data):
    """Require a 64-bit executable entry point backed by bytes in an executable segment."""
    if data.startswith(b"\x7fELF"):
        require(len(data) >= 64 and data[4:7] == b"\x02\x01\x01", "Expected little-endian ELF64")
        kind, machine, version, entry, table = struct.unpack_from("<HHIQQ", data, 16)
        stride, count = struct.unpack_from("<HH", data, 54)
        require(kind in (2, 3) and version == 1 and entry and stride == 56
                and 64 <= table <= len(data) - stride * count, "Invalid ELF program table")
        target = {62: "linux-x64", 183: "linux-arm64"}.get(machine)
        for i in range(count):
            kind, flags, offset, base, _, size = struct.unpack_from("<IIQQQQ", data, table + i * stride)
            if target and kind == 1 and flags & 1 and base <= entry < base + size and offset + size <= len(data):
                return target
    elif data.startswith(b"MZ"):
        require(len(data) >= 64, "Short DOS header")
        pe = struct.unpack_from("<I", data, 60)[0]
        require(64 <= pe <= len(data) - 24 and data[pe:pe+4] == b"PE\0\0", "Invalid PE header")
        machine, count, size, flags = struct.unpack_from("<HH12xHH", data, pe + 4)
        table = pe + 24 + size
        require(flags & 2 and not flags & 0x2000 and size >= 112 and table + 40 * count <= len(data)
                and data[pe+24:pe+26] == b"\x0b\x02", "Expected a PE32+ executable")
        entry = struct.unpack_from("<I", data, pe + 40)[0]
        target = {0x8664: "windows-x64", 0xAA64: "windows-arm64"}.get(machine)
        for i in range(count):
            base, raw, offset, flags = struct.unpack_from("<III12xI", data, table + 40*i + 12)
            if target and entry and flags & 0x20000000 and base <= entry < base + raw and offset + raw <= len(data):
                return target
    raise ValueError("Unsupported or incomplete native executable")


def inspect_native(path):
    data = path.read_bytes()
    target = native_target(data)
    require(target == host_target(), f"Incompatible machine: {target}, expected {host_target()}")
    return {"name": path.name, "target": target, "sha256": sha256(data).hexdigest()}


def stop_tree(process):
    """Only stop a subprocess started in its own session by this driver."""
    if process.poll() is not None:
        return
    if WINDOWS:
        sp.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=True,
               capture_output=True, timeout=15)
    else:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait(timeout=15)


def spawn(argv, **kwargs):
    return sp.Popen(argv, stdout=sp.PIPE, stderr=sp.PIPE, start_new_session=not WINDOWS,
                    creationflags=sp.CREATE_NEW_PROCESS_GROUP if WINDOWS else 0, **kwargs)


def interrupt(compiler, msvc):
    # GCC/Clang wait for further source on stdin. MSVC reads a large, disposable translation unit.
    if msvc:
        Path("busy.cpp").write_text("".join(f"int f{i}() {{return {i};}}\n" for i in range(50000)))
        cmd = [compiler, "/nologo", "/c", "busy.cpp", "/Fobusy.obj"]
    else:
        cmd = [compiler, "-x", "c++", "-c", "-", "-o", "busy.o"]
    process = spawn(cmd, stdin=sp.PIPE)
    try:
        if not msvc:
            process.stdin.write(b"int unfinished() {\n")
            process.stdin.flush()
        time.sleep(0.08)
        require(process.poll() is None, "Compiler exited before interruption")
    finally:
        stop_tree(process)
        process.communicate(timeout=10)
    require(process.returncode != 0, "Interrupted compiler reported success")
    print("Interrupted compiler and reaped child", file=sys.stderr)
    return 17


# This program has no Orbit dependencies. A separate C translation unit owns the callback.
MAIN = r'''#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>
struct Record { std::uint8_t a; std::uint64_t b; std::int16_t c; };
extern "C" int bridge(Record, size_t, size_t, size_t, int (*)(int));
int leaf();
int touch(int n) { return n + 7; }
struct Trace {
    std::string& log;
    char tag;
    ~Trace() { log += tag; }
};
template<class T> void nested(T& log) {
    Trace inner{log, 'i'};
    throw 17;
}
int main(int argc, char** argv) {
    std::string log;
    try { Trace outer{log, 'o'}; nested(log); }
    catch (int value) { if (value != 17 || log != "io") return 3; }
    Record item{255, 0x100000001ULL, -7};
    if (!bridge(item, sizeof(item), alignof(Record), offsetof(Record, b), touch)) return 4;
    if (argc != 2 || std::string(argv[1]) != "check input") {
        std::fputs("invalid", stderr);
        return 2;
    }
#ifdef _WIN32
    auto output = _wgetenv(L"ORBIT_RECEIPT");
#else
    auto output = std::getenv("ORBIT_RECEIPT");
#endif
    if (!output) return 5;
    std::ifstream asset("value.txt");
    int n = 0;
    if (!(asset >> n) || n != 1) return 6;
    auto answer = std::to_string(leaf() + n + BONUS);
    std::ofstream file(std::filesystem::path(output), std::ios::binary);
    file.write("A\0\xff", 3);
    file << answer;
    file.close();
    if (!file) return 7;
    std::fputs(answer.c_str(), stdout);
}
'''
BRIDGE = r'''#include <stddef.h>
#include <stdint.h>
struct Record { uint8_t a; uint64_t b; int16_t c; };
int bridge(struct Record r, size_t size, size_t align, size_t offset, int (*cb)(int)) {
    return sizeof(r) == size && _Alignof(struct Record) == align && offsetof(struct Record, b) == offset
        && r.a == 255 && r.b == 0x100000001ULL && r.c == -7 && cb(1) == 8 && cb(2) == 9 && cb(3) == 10;
}
'''


class Run:
    def __init__(self, out, work, ewiz, compiler):
        self.out, self.work, self.ewiz, self.compiler = out, work, ewiz, compiler
        self.msvc = Path(compiler).stem.lower() in ("cl", "clang-cl")
        self.tmp = work / "temporary"
        self.tmp.mkdir()
        self.receipt = work / "receipt.bin"
        self.env = dict(os.environ, TEMP=str(self.tmp), TMP=str(self.tmp), TMPDIR=str(self.tmp),
                        ORBIT_RECEIPT=str(self.receipt))
        self.logs = []
        self.approved = {}
        self.case = "B05"

    def command(self, label, argv, cwd=None, expected=0, timeout=90):
        cmd = [str(x) for x in argv]
        start = time.monotonic()
        child = spawn(cmd, cwd=cwd or self.work, env=self.env, stdin=sp.DEVNULL)
        try:
            stdout, stderr = child.communicate(timeout=timeout)
        except sp.TimeoutExpired:
            stop_tree(child)
            child.communicate(timeout=10)
            raise
        event = {"name": label, "argv": cmd, "seconds": round(time.monotonic() - start, 3),
                 "exit": child.returncode, "stdout": stdout.decode(errors="replace"),
                 "stderr": stderr.decode(errors="replace")}
        self.logs.append(event)
        write_json(self.out / "commands.json", self.logs)
        require(child.returncode == expected, f"{label}: exit {child.returncode}: {event['stderr'][-500:]}")
        return stdout, stderr

    def pack(self, source, name, pin=None):
        package = self.out / (name + ".ewz")
        stdout, _ = self.command(name, [self.ewiz, "lab", "pack-project", source, package])
        actual = digest(package)
        require(stdout.split() and stdout.split()[0].decode() == actual, "Packer reported a wrong digest")
        verify_archive(package, fingerprint(source), pin or actual)
        self.approved[package] = actual
        return package

    def launch(self, label, package, build, run, args=(), expected=0, pin=None):
        recipe = self.out / (label + ".json")
        write_json(recipe, {"build": build, "run": run})
        cmd = [self.ewiz, "lab", "run-project", package, "--sha256", pin or self.approved[package], "--recipe", recipe]
        if args:
            cmd.extend(["--", *args])
        output = self.command(label, cmd, expected=expected)
        require(not list(self.tmp.glob("project test *")), f"{label}: leaked a build directory")
        return output

    def build(self, sources, output, bonus=0):
        if self.msvc:
            return [self.compiler, "/nologo", "/EHsc", "/std:c++17",
                    f"/DBONUS={bonus}", *sources, "/Fe" + str(output)]
        return [self.compiler, "-std=c++17", "-DBONUS=" + str(bonus), *sources, "-o", str(output)]

    def reject(self, package):
        marker = self.work / "unexpected-launch"
        touch = [sys.executable, "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).touch()", str(marker)]
        def rejected(name, path, pin=None):
            stdout, stderr = self.launch("reject-" + name, path, [touch], touch, expected=1, pin=pin or digest(path))
            require(stderr and not stdout and not marker.exists(), f"{name}: command started or missing diagnostic")
        rejected("wrong-pin", package, "0" * 64)
        with ZipFile(package) as archive:
            info = {entry.filename: entry for entry in archive.infolist()}
            members = [(name, archive.read(name)) for name in info]
        first, data = members[0]
        cases = {
            "missing": members[1:],
            "duplicate": [members[0], *members],
            "changed": [(first, data + b"x"), *members[1:]],
            "path": [("project/../outside", data), *members[1:]],
            "case": [("project/" + first[8:].swapcase(), data), *members],
            "manifest": [*members[:-1], ("manifest.json", b"{")],
            "compression": members,
        }
        path = self.work / "damaged.ewz"
        for name, entries in cases.items():
            with ZipFile(path, "w") as archive:
                with warnings.catch_warnings():
                    warnings.filterwarnings("ignore", message="Duplicate name:")
                    for member, payload in entries:
                        # Keep original timestamps, permissions and order for all unaffected entries.
                        meta = copy.copy(info.get(member, info[first]))
                        meta.filename = member
                        archive.writestr(meta, payload, compress_type=ZIP_DEFLATED if name == "compression" else ZIP_STORED)
            rejected(name, path)
        path.write_bytes(package.read_bytes()[:-32])
        rejected("truncated", path)
        with path.open("wb") as file:
            file.truncate(16 * 1024**2 + 1)
        rejected("oversized", path)
        require(not (self.tmp / "outside").exists(), "Archive wrote outside extraction root")

    def program(self, folder, archive, sources, name, bonus=0, expected=b"42", invalid=False):
        receipt = self.receipt
        args = ["invalid" if invalid else "check input"] if sources[0] == "main.cpp" else []
        code = 2 if invalid else 0
        results = []
        for side in ("direct", "packaged"):
            label = name + "-" + side
            binary = self.work / (label + EXE)
            build = []
            if args:
                build.append([self.compiler, "/nologo", "/std:c11", "/c", "bridge.c", "/Fobridge.o"]
                             if self.msvc else [self.compiler, "-x", "c", "-std=c11", "-c", "bridge.c", "-o", "bridge.o"])
            build.append(self.build(sources, binary, bonus))
            build.append([sys.executable, SCRIPT, "--inspect", str(binary)])
            receipt.unlink(missing_ok=True)
            if side == "direct":
                clean = self.work / (label + " source")
                shutil.copytree(folder, clean)
                for i, cmd in enumerate(build):
                    self.command(f"{label}-{i}", cmd, clean)
                stdout, stderr = self.command(label, [binary, *args], clean, code)
            else:
                stdout, stderr = self.launch(label, archive, build, [str(binary)], args, code)
            require(stdout == expected, label + ": unexpected stdout")
            if invalid:
                require(stderr.endswith(b"invalid"), label + ": missing stderr")
            data = receipt.read_bytes() if receipt.exists() else None
            require(data == (b"A\0\xff" + expected if args and not invalid else None), label + ": output mismatch")
            results.append({**inspect_native(binary), "stdout": stdout.decode(), "exit": code,
                            "receipt": data.hex() if data else None})
        return results

    def failures(self, project, archive):
        marker = self.work / "unexpected-program"
        run = [sys.executable, "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).touch()", str(marker)]
        def fails(label, package, cmd, reason):
            stdout, stderr = self.launch(label, package, [cmd], run, expected=1)
            require(not stdout and reason.lower() in stderr.lower() and not marker.exists(),
                    f"{label}: missing {reason!r} diagnostic or unexpected launch")

        fails("missing-tool", archive, [str(self.work / "absent-compiler")], b"absent-compiler")
        fails("interrupted", archive, [sys.executable, SCRIPT, "--interrupt", self.compiler],
              b"Interrupted compiler and reaped child")
        leaf = project / "leaf.cpp"
        broken = self.work / ("broken" + EXE)
        for label, content, match in [
            ("syntax", "int main() { return !!!; }", b"leaf.cpp"),
            ("unresolved", "int absent_export(); int main() {return absent_export();}", b"absent_export"),
            ("duplicate", "int conflicting_symbol() {return 1;} int main(){return conflicting_symbol();}", b"conflicting_symbol"),
            ("unsupported", '#error unsupported_capability', b"unsupported_capability"),
            ("missing-include", '#include "absent_orbit_dependency.h"', b"absent_orbit_dependency.h"),
        ]:
            leaf.write_text(content)
            sources = ["leaf.cpp"]
            if label == "duplicate":
                (project / "other.cpp").write_text("int conflicting_symbol() {return 2;}")
                sources.append("other.cpp")
            bad = self.pack(project, "fixture-" + label)
            fails(label, bad, self.build(sources, broken), match)
            require(not broken.exists(), f"{label}: partial build remained runnable")
        (project / "other.cpp").unlink()


def exercise(run, source, pin, report, native):
    cases = report["cases"]
    def record(case, observation):
        cases[case]["observed"] = observation
        if not cases[case]["gap"]:
            cases[case]["status"] = "pass"

    run.case = "B01"
    original = reviewed_sources(source, pin, run.out)
    write_json(run.out / "source.json", original)
    app = run.pack(source, "Orbit-cpp", pin)
    report["package_sha256"] = digest(app)
    record("B01", f"{len(original)} reviewed files and manifest matched the pinned digest")
    run.case = "B03"
    relocated = run.work / "new location 雪"
    shutil.copytree(source, relocated)
    repeat = run.pack(relocated, "repeat", pin)
    require(app.read_bytes() == repeat.read_bytes(), "Repeat package was not byte-identical")
    record("B03", "Relocated source produced identical archive bytes on this host")
    run.case = "R04"
    run.reject(app)
    record("R04", "Rejected wrong digest, missing, duplicate, altered, unsafe, case-colliding, malformed, "
                  "compressed, truncated and oversized packages before the first build command")
    run.case = "B05"
    run.command("toolchain", [run.compiler] if run.msvc else [run.compiler, "--version"])
    run.case = "B02"
    report["core"] = run.program(source, app, ["core/model.cpp", "core/test.cpp"], "core", expected=b"")
    report["native"] = [inspect_native(file) for file in native]
    if len({file.resolve() for file in native}) >= 2:
        cases["B02"]["gap"] = ""
    record("B02", f"Verified native core executable headers and {len(native)} supplied application headers")

    run.case = "B04"
    other = run.work / "unrelated app"
    other.mkdir()
    (other / "main.cpp").write_text(MAIN)
    (other / "bridge.c").write_text(BRIDGE)
    (other / "value.txt").write_bytes(b"1\r\n")
    leaf = other / "leaf.cpp"
    leaf.write_bytes(b"int leaf(){return 41;}\n")
    sources = ["main.cpp", "leaf.cpp", "bridge.o"]
    fixture = run.pack(other, "unrelated")
    report["independent"] = run.program(other, fixture, sources, "answer")
    report["invalid_input"] = run.program(other, fixture, sources, "invalid", expected=b"", invalid=True)
    record("B04", "Direct and packaged stdout, binary receipt and exits 0 and 2 matched known answers")
    record("B09", "Separate C and C++ units agreed on record size, alignment, offset, field values and three callbacks")
    record("B10", "Template exception caught with nested cleanup in reverse order, then normal execution")
    run.case = "B07"
    stamp = leaf.stat()
    leaf.write_bytes(b"int leaf(){return 51;}\n")
    os.utime(leaf, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    require(leaf.stat().st_size == stamp.st_size and leaf.stat().st_mtime_ns == stamp.st_mtime_ns,
            "Could not preserve size and mtime")
    changed = run.pack(other, "changed-source")
    require(digest(changed) != digest(fixture), "Same-size source edit did not change archive")
    report["changed"] = run.program(other, changed, sources, "changed", expected=b"52")
    report["flag"] = run.program(other, changed, sources, "flag", bonus=1, expected=b"53")
    run.case = "B11"
    run.failures(other, fixture)
    record("B05", "A missing compiler stopped the build with a named diagnostic")
    record("B06", "Missing include stopped the build. Verified packaged source, C dependency and input data")
    record("B08", "Mandatory unsupported compile-time capability stopped execution with a named diagnostic")
    record("B11", "Compiler syntax error, missing and duplicate symbols and interrupted compiler blocked launch")
    run.case = "B07"
    leaf.write_bytes(b"int leaf(){return 41;}\n")
    report["retry"] = run.program(other, fixture, sources, "recovery")
    record("B07", "A same-size preserved-mtime edit changed 42 to 52, a flag changed 52 to 53. "
                  "Rebuilt the original after interruption and recovered 42")
    run.case = "B01"
    require(fingerprint(source) == original, "Original project changed during checks")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--inspect":
        inspect_native(Path(sys.argv[2]))
        return 0
    if len(sys.argv) == 3 and sys.argv[1] == "--interrupt":
        return interrupt(sys.argv[2], Path(sys.argv[2]).stem.lower() in ("cl", "clang-cl"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ewiz", default="ewiz")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--native", type=Path, action="append", default=[])
    parser.add_argument("--compiler", default=os.environ.get("CXX") or ("cl" if WINDOWS else "c++"))
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if bool(args.source) != bool(args.sha256):
        parser.error("--source and --sha256 must be used together")
    out = args.output.resolve()
    if args.source and (args.source.is_symlink() or not args.source.is_dir()):
        parser.error("Expected a regular directory for --source")
    if args.source and args.source.resolve() in (out, *out.parents):
        parser.error("Keep evidence outside the candidate")
    if (ROOT / "tests/orbit") in (out, *out.parents):
        parser.error("Keep evidence outside tests/orbit")
    if out.exists():
        parser.error("Choose a new evidence directory")
    out.mkdir(parents=True)
    ids = [f"B{i:02}" for i in range(1, 12)] + ["R04"]
    report = {"cases": {key: {"status": "pending", "gap": GAPS.get(key, ""), "observed": "Not run"}
                        for key in ids}, "controls": "pending"}
    run = None
    try:
        report["target"] = host_target()
        compiler, ewiz = shutil.which(args.compiler), shutil.which(args.ewiz)
        if not compiler or not ewiz:
            raise NotImplementedError(f"Missing tool: {args.compiler if not compiler else args.ewiz}")
        with tempfile.TemporaryDirectory(prefix="Orbit build checks ") as temp:
            work = Path(temp)
            source = work / "Orbit source"
            if args.source:
                fingerprint(args.source)
                shutil.copytree(args.source, source)
                pin = args.sha256
            else:
                report["revision"], pin = export_head(source)
            run = Run(out, work, str(Path(ewiz).absolute()), str(Path(compiler).absolute()))
            report["compiler_sha256"] = digest(Path(compiler))
            report["ewiz_sha256"] = digest(Path(ewiz))
            run.command("runner", [ewiz, "--version"])
            exercise(run, source, pin, report, args.native)
        report["controls"] = "pass"
    except NotImplementedError as error:
        report.update(controls="blocked", reason=str(error))
        return 3
    except (OSError, ValueError, sp.SubprocessError, RuntimeError, BadZipFile) as error:
        if run:
            report["cases"][run.case].update(status="fail", observed=str(error))
        report.update(controls="fail", reason=str(error))
        return 1
    finally:
        write_json(out / "report.json", report)
        print(report["controls"], report.get("reason", ""), out / "report.json")
    return 3 if args.strict and any(c["status"] != "pass" for c in report["cases"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
