"""Compare a trusted local Linux command with its packaged EWZ companion."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

FLAGS = ("--version", "--help", "--ewz-test-unknown-flag")


def check(ewiz, binary, package=None):
    """Use a fresh profile and a space and Unicode in both the path and cwd."""
    with tempfile.TemporaryDirectory(prefix="EWZ 雪 ") as temp:
        work = Path(temp)
        env = {
            "PATH": os.defpath,
            "HOME": temp,
            "EXEWIZ_HOME": str(work / "profile"),
            "LC_ALL": "C.UTF-8",
            "XDG_DATA_HOME": str(work / "data"),
            "XDG_CONFIG_HOME": str(work / "config"),
            "XDG_CACHE_HOME": str(work / "cache"),
        }

        def invoke(*args):
            return subprocess.run(
                args,
                env=env,
                cwd=work,
                input=b"",
                capture_output=True,
                timeout=120,
                check=False,
            )

        if package is None:
            arch = {"x86_64": "x64", "aarch64": "arm64"}[platform.machine()]
            folder = work / "bin"
            folder.mkdir()
            # A mistaken dispatch to the desktop must fail even for --help.
            shutil.copy("/bin/false", folder / "desktop")
            shutil.copy(binary, folder / "ewz-cli")
            recipe = {
                "name": "Command test",
                "id": "org.exewiz.command-test",
                "version": "1.0.0",
                "mode": "install",
                "sources": [
                    {"target": "linux-" + arch, "root": "bin", "entry": "desktop"}
                ],
            }
            (work / "recipe.json").write_text(json.dumps(recipe), encoding="utf-8")
            package = work / "Command Test.ewz"
            build = invoke(
                ewiz,
                "pack",
                "recipe.json",
                "--platform-specific",
                "-o",
                package,
                "--test",
            )
            if build.returncode:
                raise RuntimeError(build.stderr.decode(errors="replace"))

        failures = []
        for flag in FLAGS:
            direct = invoke(binary, flag)
            bundled = invoke(ewiz, "exec", "--yes", package, "--", flag)
            if flag == FLAGS[-1]:
                if direct.returncode == 0 or not direct.stderr:
                    raise RuntimeError(f"{binary.name} did not reject {flag}")
            elif direct.returncode != 0 or not direct.stdout:
                raise RuntimeError(f"{binary.name} failed {flag}")
            differences = [
                field
                for field in ("returncode", "stdout", "stderr")
                if getattr(direct, field) != getattr(bundled, field)
            ]
            print(
                binary.name,
                flag,
                direct.returncode,
                bundled.returncode,
                ",".join(differences) or "match",
                flush=True,
            )
            if differences:
                failures.append(flag)
        if failures:
            raise RuntimeError(f"{binary.name} differs through EWZ for {failures}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    parser.add_argument("binary", type=Path)
    parser.add_argument(
        "--package", type=Path, help="Check an existing trusted installer"
    )
    parser.add_argument(
        "--sha256", help="Reviewed package digest, required with --package"
    )
    args = parser.parse_args()
    if platform.system() != "Linux":
        parser.error("Use a native Linux host")
    if bool(args.package) != bool(args.sha256):
        parser.error("Supply --package and --sha256 together")
    if args.package:
        args.package = args.package.resolve(strict=True)
        with args.package.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != args.sha256:
                parser.error("Unexpected package digest")
    check(
        args.ewiz.resolve(strict=True), args.binary.resolve(strict=True), args.package
    )
