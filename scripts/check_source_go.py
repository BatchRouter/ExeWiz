"""Compare a standalone PNG reader with a direct Go build on the host."""
import binascii
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", binascii.crc32(tag + data))


def fixture():
    # 3 x 1 RGBA. Alpha values 255, 127 and 0, filter type zero.
    header = struct.pack(">IIBBBBB", 3, 1, 8, 6, 0, 0, 0)
    pixels = bytes.fromhex("00 ff0000ff 00ff007f 0000ff00")
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


def main():
    ewiz = Path(sys.argv[1]).resolve(strict=True)
    source = Path(__file__).resolve().parents[1] / "research/native/pnginfo/main.go"
    with tempfile.TemporaryDirectory(prefix="EWZ PNG å ") as temp:
        work = Path(temp)
        env = dict(os.environ, EXEWIZ_HOME=str(work / "profile"), GOENV="off",
                   GOFLAGS="", GOWORK="off", GOTOOLCHAIN="local", CGO_ENABLED="0", GOPROXY="off",
                   GO111MODULE="on", GOSUMDB="off", GOVCS="*:off")
        env.pop("GOOS", None)
        env.pop("GOARCH", None)

        def run(*cmd, data=b"", success=True):
            proc = subprocess.run(cmd, input=data, capture_output=True, timeout=180, env=env, cwd=work)
            if (proc.returncode == 0) != success:
                raise RuntimeError(f"{cmd} returned {proc.returncode}: {proc.stderr[-600:]!r}")
            return proc

        suffix = ".exe" if os.name == "nt" else ""
        app, direct = work / ("PNG Info" + suffix), work / ("direct" + suffix)
        package = work / "PNG Info.ewz"
        run(ewiz, "lab", "pack-go", source, package)
        run(ewiz, "lab", "pack-go", source, package, success=False)
        sha = hashlib.sha256(package.read_bytes()).hexdigest()
        if sha != "d0000e4dc9c1f204c8d8a4eaa46771b391051796a685d6f1ea717253178703b6":
            raise ValueError(f"PNGInfo input changed. Review {sha} before updating the reference")
        with zipfile.ZipFile(package) as archive:
            if archive.namelist() != ["manifest.json", "main.go"] or (
                archive.read("main.go") != source.read_bytes().replace(b"\r\n", b"\n")
            ):
                raise ValueError("Unexpected payload")
        run(ewiz, "lab", "check", package, success=False)
        run(ewiz, "exec", "--yes", package, success=False)
        compile_go = (ewiz, "lab", "compile-go", package, "--sha256")
        run(*compile_go, "0" * 64, app, success=False)
        if app.exists():
            raise ValueError("Unreviewed program produced output")
        run(*compile_go, sha, app)
        run(*compile_go, sha, app, success=False)
        # Mirror the adapter's module language version, independently of the installed SDK.
        (work / "go.mod").write_bytes(b"module ewz.local/app\n\ngo 1.21\n")
        main_go = work / "main.go"
        main_go.write_bytes(source.read_bytes().replace(b"\r\n", b"\n"))
        run("go", "build", "-trimpath", "-buildvcs=false", "-o", direct, ".")
        for binary in (app, direct):
            valid = run(binary, data=fixture())
            if valid.stdout != b'{"width":3,"height":1,"nonOpaque":2}\n' or valid.stderr:
                raise ValueError("Incorrect pixel or stream result")
            for bad in (b"", fixture()[:-9], b"not a PNG"):
                invalid = run(binary, data=bad, success=False)
                if invalid.returncode != 2 or invalid.stdout or not invalid.stderr:
                    raise ValueError("Malformed input must fail cleanly")
        # Before go 1.22 all closures below share the loop variable. Run them
        # only after the loop so scheduling cannot change the expected output.
        main_go.write_bytes(b'''package main
import "fmt"
func main() {
    var functions []func() int
    for i := 0; i < 3; i++ {
        functions = append(functions, func() int { return i })
    }
    fmt.Println(functions[0](), functions[1](), functions[2]())
}
''')
        loop = work / "Loop.ewz"
        run(ewiz, "lab", "pack-go", main_go, loop)
        built = work / ("loop-ewz" + suffix)
        reference = work / ("loop-direct" + suffix)
        run(ewiz, "lab", "compile-go", loop, "--sha256", hashlib.sha256(loop.read_bytes()).hexdigest(), built)
        run("go", "build", "-trimpath", "-buildvcs=false", "-o", reference, ".")
        for binary in (built, reference):
            if run(binary).stdout != b"3 3 3\n":
                raise ValueError("Go 1.21 loop-variable semantics changed")
        print("PASS go 1.21 loop-variable capture in direct and EWZ builds")
        # Integer range is legal from Go 1.22. Check a useful error in both
        # paths, not just nonzero exits (a missing tool also exits nonzero).
        main_go.write_bytes(b"package main\nfunc main() { for range 3 {} }\n")
        invalid = work / "Range.ewz"
        run(ewiz, "lab", "pack-go", main_go, invalid)
        digest = hashlib.sha256(invalid.read_bytes()).hexdigest()
        for name, command in (
            ("range-direct", ("go", "build", "-trimpath", "-buildvcs=false", "-o")),
            ("range-ewz", (ewiz, "lab", "compile-go", invalid, "--sha256", digest)),
        ):
            output = work / (name + suffix)
            args = [*command, output]
            if name == "range-direct":
                args.append(".")
            rejected = run(*args, success=False)
            if output.exists() or b"main.go:2:" not in rejected.stderr or b"range" not in rejected.stderr:
                raise ValueError(f"{name} must reject the Go 1.22 syntax at main.go:2 without output")
        print("PASS go 1.21 rejects integer range with a source location and no executable")

        # Keep file size and timestamp constant while changing the source.
        # A previous build must never substitute for the changed program.
        stamp = main_go.stat().st_mtime_ns
        count_source = source.parent.parent / "utf8count/main.go"
        original = count_source.read_bytes().replace(b"\r\n", b"\n")
        for index, label in enumerate((b"bytes", b"octet")):
            main_go.write_bytes(original.replace(b"%d bytes", b"%d " + label))
            os.utime(main_go, ns=(stamp, stamp))
            package_path = work / f"Count-{index}.ewz"
            output = work / (f"count-{index}" + suffix)
            run(ewiz, "lab", "pack-go", main_go, package_path)
            digest = hashlib.sha256(package_path.read_bytes()).hexdigest()
            if index == 0 and digest != "cb4309c5f90dc8d3ab26e43a78cd43fc6a3fb3a02dfab440da37744ad25530cf":
                raise ValueError("Unexpected UTF-8 counter package")
            run(ewiz, "lab", "compile-go", package_path, "--sha256", digest, output)
            count = run(output, data="Å雪🧭".encode())
            if count.stdout != b"9 " + label + b", 3 code points\n" or count.stderr:
                raise ValueError("Unexpected UTF-8 count or stale program")
            for bad in (b"\xff", b"a" * 4097):
                invalid_input = run(output, data=bad, success=False)
                if (invalid_input.returncode != 2 or invalid_input.stdout
                        or invalid_input.stderr != b"invalid input\n"):
                    raise ValueError("UTF-8 counter must reject invalid or oversized input")
        print("PASS independent counter, invalid UTF-8, size limit and same-size source change")
        print(f"PASS PNGInfo {sha} ({package.stat().st_size} bytes): direct and EWZ builds, "
              "RGBA decode, malformed input, separate streams, exit status, overwrite refusal")


if __name__ == "__main__":
    main()
