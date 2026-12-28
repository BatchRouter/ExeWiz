"""Combine six verified kits and their host installers without merging artifacts by filename."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tomllib
from zipfile import ZipFile

RESEARCH = "ExeWiz-Research.zip"
MANUAL = "ExeWiz-Manual.html"
INSTALLERS = {"linux": (".deb", ".rpm"), "macos": (".dmg",), "windows": ("-setup.exe",)}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_files(folder, expected):
    if folder.is_symlink() or set(folder.iterdir()) != {folder / name for name in expected}:
        raise ValueError(f"Unexpected file set in {folder.name}")
    for path in folder.iterdir():
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Expected a nonempty file: {path.name}")


def check_research(root, archive, manual):
    """Compare every exported file with the checkout or a pinned generated file."""
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    prefix = f"ExeWiz-{revision[:7]}/"
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
    expected = {prefix + name: digest(root / name) for name in tracked if name}
    expected[prefix + MANUAL] = digest(manual)
    for folder, pins in (("tally", "SHA256SUMS"), ("suite", "SUITE-SHA256SUMS")):
        lines = (root / "sdk/conformance" / pins).read_text(encoding="ascii").splitlines()
        samples = {name: sha for sha, name in (line.split() for line in lines)}
        if len(samples) != 8 or len(lines) != 8:
            raise ValueError(f"Expected eight {folder} sample checksums")
        for name, sha in samples.items():
            expected[f"{prefix}samples/{folder}/{name}"] = sha
    with ZipFile(archive) as bundle:
        for entry in bundle.infolist():
            if entry.is_dir():
                if entry.filename.startswith(prefix) and ".." not in entry.filename.split("/"):
                    continue
                raise ValueError("Unexpected archive directory")
            sha = expected.pop(entry.filename, None)
            # Git leaves the mode unset for ordinary non-executable files.
            if sha is None or (entry.external_attr >> 16) not in (0, 0o100644, 0o100755):
                raise ValueError(f"Unexpected archive entry: {entry.filename}")
            with bundle.open(entry) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
                    raise ValueError(f"Incorrect archive bytes: {entry.filename}")
    if expected:
        raise ValueError(f"Missing archive file: {min(expected)}")


def stage(root, incoming, output):
    version = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8"))["package"]["version"]
    files = {name: root / name for name in ("install.sh", "install.ps1")}
    manual_digest = None
    for system, suffixes in INSTALLERS.items():
        for arch in ("x64", "arm64"):
            target = f"{system}-{arch}"
            stem = f"ExeWiz-{version}-{target}"
            kit = incoming / f"ExeWiz-{target}"
            archive = stem + (".zip" if system == "windows" else ".tar.gz")
            require_files(kit, {archive, MANUAL, "SHA256SUMS"})
            expected = f"{digest(kit / archive)}  {archive}\n"
            if (kit / "SHA256SUMS").read_text(encoding="ascii") != expected:
                raise ValueError(f"Wrong kit digest for {target}")
            manual = digest(kit / MANUAL)
            if manual_digest is not None and manual != manual_digest:
                raise ValueError(f"Manual differs for {target}")
            manual_digest = manual
            files[MANUAL] = kit / MANUAL
            files[archive] = kit / archive
            installers = incoming / f"installer-{target}"
            names = {stem + suffix for suffix in suffixes}
            require_files(installers, names)
            files.update({name: installers / name for name in names})
    research = incoming / "ExeWiz-Research"
    require_files(research, {RESEARCH})
    check_research(root, research / RESEARCH, files[MANUAL])
    files[RESEARCH] = research / RESEARCH
    output.mkdir()
    for name, path in files.items():
        shutil.copyfile(path, output / name)
    require_files(output, files)
    sums = "".join(f"{digest(output / name)}  {name}\n" for name in sorted(files))
    (output / "SHA256SUMS").write_bytes(sums.encode("ascii"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-research", action="store_true")
    if parser.parse_args().check_research:
        check_research(Path.cwd(), Path("dist") / RESEARCH, Path("dist") / MANUAL)
    else:
        stage(Path.cwd(), Path("incoming"), Path("dist"))
