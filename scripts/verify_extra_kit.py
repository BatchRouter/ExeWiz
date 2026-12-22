"""Verify a native extra preview kit built in this checkout."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib

KITS = ("windows-arm64", "linux-arm64", "macos-arm64", "macos-x64")
# The kit ships no sample packages, so prove its CLI by building one from the repository.
SAMPLE = ("build", "examples/portable/Counter", "--name", "Counter", "--id", "org.exewiz.counter")


def verify_arm64_header(path, platform):
    with path.open("rb") as binary:
        header = binary.read(64)
        if platform == "windows":
            # The DOS stub points to the PE signature and COFF machine field.
            binary.seek(int.from_bytes(header[60:64], "little"))
            valid = header[:2] == b"MZ" and binary.read(6) == b"PE\x00\x00\x64\xaa"
        else:
            # ELF64, little-endian, with e_machine set to AArch64.
            valid = header[:6] == b"\x7fELF\x02\x01" and header[18:20] == b"\xb7\x00"
    if not valid:
        raise SystemExit(f"Expected a native ARM64 executable: {path.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", choices=KITS)
    args = parser.parse_args()
    platform, _ = args.kit.split("-", 1)
    windows = platform == "windows"
    mac = platform == "macos"
    extension = ".zip" if windows else ".tar.gz"
    exe_suffix = ".exe" if windows else ""
    version = tomllib.loads(Path("Cargo.toml").read_text(encoding="utf-8"))["package"]["version"]
    dist = Path("dist")
    archive = dist / f"ExeWiz-{version}-{args.kit}{extension}"

    with tempfile.TemporaryDirectory(prefix="ExeWiz kit ") as directory:
        root = Path(directory)
        kit = root / "kit files"
        if windows:
            shutil.unpack_archive(archive, kit)
        else:
            shutil.unpack_archive(archive, kit, filter="data")
        cli = kit / f"ewiz{exe_suffix}"
        gui = kit / ("ExeWiz.app/Contents/MacOS/ExeWiz-ui" if mac else f"ExeWiz{exe_suffix}")
        manual = dist / "ExeWiz-Manual.html"
        for file in (cli, gui, kit / "LICENSE", kit / "NOTICE"):
            if not file.is_file() or file.stat().st_size == 0:
                raise SystemExit(f"Missing or empty kit file: {file.relative_to(kit)}")

        for executable in (cli, gui):
            if not mac:
                verify_arm64_header(executable, platform)
            binary = executable.read_bytes().lower().replace(b"\\", b"/")
            for runner_path in (Path.home(), Path.cwd()):
                if runner_path.as_posix().encode().lower() in binary:
                    raise SystemExit(f"Runner path embedded in {executable.name}")

        if mac:
            packaged_icon = kit / "ExeWiz.app/Contents/Resources/ExeWiz.icns"
            source_icon = Path("packaging/macos/ExeWiz.icns")
            if packaged_icon.read_bytes() != source_icon.read_bytes():
                raise SystemExit("Packaged Mac icon does not match the source icon")

        env = dict(os.environ, EXEWIZ_HOME=str(root / "isolated profile"))
        output = subprocess.check_output([cli, "--version"], cwd=kit, env=env, text=True)
        if output.split()[-1:] != [version]:
            raise SystemExit(f"Expected CLI version {version}, got {output.strip()!r}")
        if not manual.is_file() or manual.stat().st_size == 0:
            raise SystemExit("Missing or empty standalone manual: dist/ExeWiz-Manual.html")
        sample = root / "Counter.ewz"
        subprocess.run([cli, *SAMPLE, "-o", sample, "--test"], env=env, check=True)

    with archive.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    checksum = f"{digest}  {archive.name}"
    (dist / "SHA256SUMS").write_bytes((checksum + "\n").encode("ascii"))
    print(checksum)
    if output_file := os.environ.get("GITHUB_OUTPUT"):
        with Path(output_file).open("a", encoding="utf-8") as file:
            print(f"archive={archive.as_posix()}", file=file)


if __name__ == "__main__":
    main()
