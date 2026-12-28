"""Compare independent programs with direct builds and exact input/output vectors."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SUM = ROOT / "research/native/sum"
PINS = {
    "rs": "aef35ef30f661148d52117b03cdd96a3b435f899a78d0f023d82bd8fa80a7333",
    "c": "acfc5deebcbfcb7d744021496446b9c401a2e511d61fa0dac33a28206c20fd3c",
    "cpp": "cb09a2191e2f0dd23f6cb2946c483febceec6061ae3cc6d9479b89bd6fd0807e",
    "go": "cc34ce103adee222b7df4fcfbd358cbb735555fc0263b1bb9132bea862283c0e",
}
CSHARP = {"cs": "351eb2ea5da7cedafd462a0368c2aebe76b09ef8dd600386f2a42c02f71b6eb8"}
WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""
VALID = [
    (b"2 -5 9\n", 6), (b"\t-0 0004\r\n-3", 1),
    (b"-2147483648 2147483647", -1), (b"2147483647 2147483647", 4294967294),
    (b"-2147483648 -2147483648", -4294967296), (b"1 " * 2048, 2048),
    (b"0" * 4095 + b"7", 7),
]
INVALID = [b"", b" \t\r\n", b"2 x\n", b"1 2x", b"+3", b"4.2", b"2147483648",
           b"-2147483649", b"--1", b"0\x001", b"1\x1a", b"\xff", b"0" * 4097,
           b"1\v2", "1\u00a02".encode()]


def target(path):
    """Read the actual executable header without relying on filename or Python's architecture."""
    with path.open("rb") as stream:
        header = stream.read(64)
        if header[:4] == b"\x7fELF" and header[4:6] == b"\x02\x01":
            cpu = {62: "amd64", 183: "arm64"}[struct.unpack_from("<H", header, 18)[0]]
            return "linux/" + cpu
        if header[:2] == b"MZ":
            stream.seek(struct.unpack_from("<I", header, 60)[0])
            if stream.read(4) == b"PE\0\0":
                cpu = {0x8664: "amd64", 0xAA64: "arm64"}[struct.unpack("<H", stream.read(2))[0]]
                return "windows/" + cpu
        if header[:4] == bytes.fromhex("cffaedfe"):
            cpu = {0x1000007: "amd64", 0x100000C: "arm64"}[struct.unpack_from("<I", header, 4)[0]]
            return "darwin/" + cpu
    raise ValueError(f"Unknown native image for {path.name}")


def image_comparison(built, direct):
    """Classify a difference without altering either executable or its raw digest."""
    if built == direct:
        return "identical"
    # The COFF header follows the four-byte PE signature. Only its four-byte
    # TimeDateStamp field may differ for the narrow classification below.
    if len(built) == len(direct) and len(built) >= 64 and built[:2] == b"MZ":
        pe = struct.unpack_from("<I", built, 60)[0]
        if (64 <= pe <= len(built) - 24 and built[pe:pe + 4] == b"PE\0\0"
                and built[:pe + 8] == direct[:pe + 8]
                and built[pe + 12:] == direct[pe + 12:]):
            return "coff-timestamp-only"
    return "other-difference"


def direct_build(ext, dest):
    if ext == "go":
        return ["go", "build", "-trimpath", "-buildvcs=false", "-o", dest, "."]
    if ext == "rs":
        return ["rustc", "--edition=2021", "-O", "main.rs", "-o", dest]
    cpp = ext == "cpp"
    std = "c++17" if cpp else "c17"
    if WINDOWS:
        return ["cl", "/nologo", "/O2", "/utf-8", "/std:" + std,
                *(["/EHsc"] if cpp else []), "main." + ext, "/Fe:" + dest.name]
    return ["c++" if cpp else "cc", "-O2", "-std=" + std, "main." + ext, "-o", dest]


def check(ewiz, ext, pin):
    with tempfile.TemporaryDirectory(prefix="EWZ Sum å ") as temp:
        work = Path(temp)
        env = dict(os.environ, EXEWIZ_HOME=str(work / "profile"), GOENV="off",
                   GOFLAGS="", GOWORK="off", GOTOOLCHAIN="local", CGO_ENABLED="0",
                   GOPROXY="off", GO111MODULE="on", GOSUMDB="off", GOVCS="*:off")
        for variable in ("GOOS", "GOARCH", "CL", "_CL_"):
            env.pop(variable, None)

        def run(*cmd, data=b"", success=True):
            result = subprocess.run(cmd, input=data, capture_output=True, timeout=180, env=env, cwd=work)
            if (result.returncode == 0) != success:
                raise RuntimeError(f"{cmd} exited {result.returncode}: {result.stderr[-600:]!r}")
            return result

        def verify(cmd, data, expected):
            proc = run(*cmd, data=data, success=expected is not None)
            want = (2, b"", b"invalid\n") if expected is None else (0, f"{expected}\n".encode(), b"")
            if (proc.returncode, proc.stdout, proc.stderr) != want:
                raise ValueError(f"{ext} stream or exit mismatch on {data[:40]!r}")

        src = work / ("main." + ext)
        code = (SUM / src.name).read_bytes().replace(b"\r\n", b"\n")
        package = work / "Sum program.ewz"
        src.write_bytes(code.replace(b"\n", b"\r\n"))
        run(ewiz, "lab", "pack-source", src, package)
        src.write_bytes(code)
        other = work / "second.ewz"
        run(ewiz, "lab", "pack-source", src, other)
        if package.read_bytes() != other.read_bytes() or hashlib.sha256(package.read_bytes()).hexdigest() != pin:
            raise ValueError(f"Unreviewed source package for {ext}")
        with zipfile.ZipFile(package) as z:
            if z.namelist() != ["manifest.json", src.name] or z.read(src.name) != code:
                raise ValueError("Unexpected content in source archive")
        out = work / ("built" + EXE)
        direct = work / ("direct" + EXE)
        if ext == "go":
            (work / "go.mod").write_bytes(b"module ewz.local/app\n\ngo 1.21\n")
        compile_cmd = [ewiz, "lab", "compile-source", package, "--sha256"]
        runner = [ewiz, "lab", "run-source", package, "--sha256"]
        run(ewiz, "exec", "--yes", package, success=False)
        run(*compile_cmd, "0" * 64, out, success=False)
        run(*runner, "0" * 64, success=False)
        if ext != "go":
            run(ewiz, "lab", "compile-go", package, "--sha256", pin, out, success=False)
        if out.exists():
            raise ValueError("Unreviewed input produced an executable")
        run(*compile_cmd, pin, out)
        run(*compile_cmd, pin, out, success=False)
        if ext == "cs":
            shutil.copyfile(ROOT / "sdk/conformance/Tally.csproj", work / "app.csproj")
            (work / "empty-feed").mkdir()
            run("dotnet", "publish", "app.csproj", "-c", "Release", "-o", "out",
                "--source", "empty-feed", "-p:NuGetAudit=false", "-p:UseSharedCompilation=false",
                "-p:ImportDirectoryBuildProps=false", "-p:ImportDirectoryBuildTargets=false")
            direct = work / "out" / ("app" + EXE)
        else:
            run(*direct_build(ext, direct))
        filename = "input $(literal) - 1.txt"
        (work / filename).write_bytes(b"100 -3 9\r\n")
        for binary in (direct, out):
            if target(binary) != target(ewiz):
                raise ValueError(f"{ext} output CPU differs from the native launcher")
            for data, total in VALID:
                verify([binary], data, total)
            for data in INVALID:
                verify([binary], data, None)
            verify([binary, filename], b"1", 106)
            verify([binary, "missing"], b"1", None)
            verify([binary, "a", "b"], b"1", None)
        verify([*runner, pin], b"2 -5 9\n", 6)
        verify([*runner, pin, "--", filename], b"1", 106)
        verify([*runner, pin], b"2 x\n", None)
        malformed = work / "bad.ewz"
        src.write_bytes(b"this is invalid source!\n")
        run(ewiz, "lab", "pack-source", src, malformed)
        dest = work / ("bad" + EXE)
        bad = run(ewiz, "lab", "compile-source", malformed, "--sha256",
                  hashlib.sha256(malformed.read_bytes()).hexdigest(), dest, success=False)
        if dest.exists() or src.name.encode() not in bad.stderr or bad.stdout:
            raise ValueError(f"{ext} malformed build lacked a source diagnostic or left output")
        built_bytes, direct_bytes = out.read_bytes(), direct.read_bytes()
        return {"package_sha256": pin, "package_bytes": package.stat().st_size,
                "executable_sha256": hashlib.sha256(built_bytes).hexdigest(),
                "direct_sha256": hashlib.sha256(direct_bytes).hexdigest(),
                "image_comparison": image_comparison(built_bytes, direct_bytes),
                "executable_bytes": out.stat().st_size, "vectors_per_binary": len(VALID) + len(INVALID) + 3,
                "foreground_checks": 3, "diagnostic": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--expected-host")
    parser.add_argument("--profile", choices=["base", "csharp", "all"], default="base",
                        help="Base covers Rust, C, C++ and Go. C# requires the .NET 10 Native AOT packs.")
    args = parser.parse_args()
    launcher = args.ewiz.resolve(strict=True)
    if args.expected_host and target(launcher) != args.expected_host:
        raise ValueError("Host and launcher architecture differ")
    results = {}
    profiles = {"base": PINS, "csharp": CSHARP, "all": PINS | CSHARP}
    for extension, sha in profiles[args.profile].items():
        results[extension] = check(launcher, extension, sha)
        print(f"PASS {extension}: {results[extension]}", flush=True)
    if args.report:
        report = {"target": target(launcher), "os": platform.system(), "results": results}
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
