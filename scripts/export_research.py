"""Bundle the committed ExeWiz tree, offline handbook and verified source samples."""

import argparse
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def checked_samples(folder, checksums):
    expected = {name: digest for digest, name in
                (line.split() for line in checksums.splitlines())}
    if len(expected) != 8 or set(expected) != {p.name for p in folder.iterdir()}:
        raise ValueError(f"Unexpected sample inventory in {folder.name}")
    for name, digest in sorted(expected.items()):
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.suffix != ".ewz":
            raise ValueError(f"Expected a regular EWZ file for {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Sample digest mismatch for {name}")
        yield name, data


def export(runner, output):
    from build_manual import build

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    revision = git("rev-parse", "HEAD").decode().strip()
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Commit tracked changes before exporting the research archive")
    prefix = f"ExeWiz-{revision[:7]}/"
    with TemporaryDirectory() as work:
        staging = Path(work)
        archive = staging / "source.zip"
        git("archive", "--format=zip", f"--prefix={prefix}", "-o", str(archive), revision)
        manual = staging / "ExeWiz-Manual.html"
        build(manual)
        with ZipFile(archive, "a") as bundle:
            stamp = bundle.infolist()[0].date_time

            def add(name, data):
                info = ZipInfo(prefix + name, stamp)
                info.external_attr = 0o100644 << 16
                bundle.writestr(info, data, compress_type=ZIP_DEFLATED)

            add(manual.name, manual.read_bytes())
            for command, folder, sums in (("pack", "tally", "SHA256SUMS"),
                                          ("pack-suite", "suite", "SUITE-SHA256SUMS")):
                dest = staging / folder
                subprocess.run([runner, "lab", command, dest], check=True, cwd=staging)
                pins = bundle.read(prefix + "sdk/conformance/" + sums).decode("ascii")
                for name, data in checked_samples(dest, pins):
                    add(f"samples/{folder}/{name}", data)
        if git("diff", "--name-only", revision, "--"):
            raise ValueError("The checkout changed during export")
        with ZipFile(archive) as bundle:
            if bundle.testzip() or len(set(bundle.namelist())) != len(bundle.namelist()):
                raise ValueError("Damaged archive or duplicate names")
        data = archive.read_bytes()
        output.parent.mkdir(exist_ok=True, parents=True)
        with output.open("xb") as stream:
            stream.write(data)
        print(f"{hashlib.sha256(data).hexdigest()}  {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path, help="Path to the development ewiz binary")
    parser.add_argument("output", type=Path, help="New ZIP file")
    args = parser.parse_args()
    export(args.runner.resolve(strict=True), args.output)
