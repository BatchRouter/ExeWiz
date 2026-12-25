"""Build offline installers from SHA-256 pinned public Wiz archives.

Archive checks and macOS staging adapted from BatchRouter/StartWiz
12c464e663bc2e81a95abf3d2b85da757291f62a, scripts/package-apps.py (Apache-2.0).
"""

import argparse
import hashlib
import json
import plistlib
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

BASE = Path(__file__).resolve().parent
TARGETS = {"windows-x64", "windows-arm64", "macos-x64", "macos-arm64", "linux-x64", "linux-arm64"}
WINDOWS = {"FileWiz", "KeyWiz", "ShellWiz"}
UNIVERSAL = {"CopyWiz", "ExeWiz", "McpWiz", "ZipWiz"}
# These command binaries open a desktop on a dedicated zero-argument basename.
DESKTOP_COMMANDS = {"GrepWiz", "BenchWiz", "WatchWiz", "HashWiz", "McpWiz", "TaskWiz"}
CLI = {
    "ApiWiz": "awz", "BenchWiz": "bwiz", "CopyWiz": "cwz", "DiskWiz": "dwz",
    "ExeWiz": "ewiz", "GrepWiz": "gwz", "HashWiz": "hwz", "McpWiz": "mwz",
    "SearchWiz": "srw", "SpaceWiz": "swz", "TaskWiz": "twz", "WatchWiz": "wwz",
    "ZipWiz": "zwz",
}
LIMIT = 1024**3


def platforms(name):
    if name in WINDOWS:
        return {"windows-x64"}
    if name in UNIVERSAL:
        return TARGETS
    return TARGETS - {"linux-arm64", "windows-arm64"}


def validate(pins):
    if pins.keys() != WINDOWS | CLI.keys():
        raise ValueError("Expected one release for every native app except the StartWiz bootstrap")
    for name, pin in pins.items():
        version = pin["version"]
        if not re.fullmatch(r"[A-Za-z]+Wiz", name) or not re.fullmatch(r"v\d+\.\d+\.\d+", version):
            raise ValueError(f"Invalid name or version for {name}")
        if pin["targets"].keys() != platforms(name):
            raise ValueError(f"Outdated release or missing platform for {name}")
        for target, asset in pin["targets"].items():
            file = asset["file"]
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.(zip|tar\.gz)", file):
                raise ValueError(f"Invalid release asset for {name}")
            if file.endswith(".zip") != target.startswith("windows-"):
                raise ValueError(f"Wrong archive type for {target}")
            if not re.fullmatch(r"[0-9a-f]{64}", asset["sha256"]) or not 0 < asset["size"] < LIMIT:
                raise ValueError(f"Invalid release digest or length for {file}")


def fetch(name, version, asset, directory, cache=None):
    filename = asset["file"]
    if cache:
        archive = cache / name / version / filename
    else:
        archive = directory / filename
        url = f"https://github.com/BatchRouter/{name}/releases/download/{version}/{filename}"
        subprocess.run(["curl", "--fail", "--show-error", "--silent", "--location",
                        "--proto", "=https", "--retry", "4", "--max-time", "180",
                        "--max-filesize", str(asset["size"]), "-o", str(archive), url], check=True)
    with archive.open("rb") as f:
        if archive.stat().st_size != asset["size"] or hashlib.file_digest(f, "sha256").hexdigest() != asset["sha256"]:
            raise ValueError(f"Release verification failed for {filename}")
    return archive


def relative(raw):
    path = PurePosixPath(raw)
    if path.is_absolute() or ".." in path.parts or "\\" in raw or ":" in raw or "\0" in raw:
        raise ValueError(f"Invalid archive path {raw!r}")
    if any(part.endswith((" ", ".")) or part.split(".")[0].upper() in
           {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}
           for part in path.parts):
        raise ValueError(f"Unsafe archive component in {raw!r}")
    return path


def extract(archive, root):
    """Expand regular files only. Recreate flat compatibility aliases as copies."""
    root.mkdir()
    total = 0
    aliases = []
    names = set()

    def destination(raw, size):
        nonlocal total
        rel = relative(raw)
        key = str(rel).casefold()
        total += size
        if not rel.parts or key in names or size < 0 or total > LIMIT or len(names) >= 10000:
            raise ValueError(f"Invalid archive member or size {raw!r}")
        names.add(key)
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def write(path, stream, size, mode):
        with stream, path.open("xb") as f:
            shutil.copyfileobj(stream, f)
        if path.stat().st_size != size:
            raise ValueError(f"Bad extracted length for {path.name}")
        path.chmod(0o755 if mode & 0o111 else 0o644)

    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                if member.is_dir():
                    continue
                mode = member.external_attr >> 16
                if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
                    raise ValueError(f"Invalid ZIP record {member.filename}")
                path = destination(member.filename, member.file_size)
                write(path, z.open(member), member.file_size, mode)
    else:
        with tarfile.open(archive, "r:gz") as t:
            for member in t:
                if member.isdir():
                    continue
                path = destination(member.name, member.size)
                if member.issym() and len(relative(member.linkname).parts) == 1:
                    aliases.append((path, path.parent / member.linkname))
                elif member.isfile():
                    write(path, t.extractfile(member), member.size, member.mode)
                else:
                    raise ValueError(f"Unsupported tar entry {member.name}")
    for path, target in aliases:
        if not target.is_file() or total + target.stat().st_size > LIMIT:
            raise ValueError(f"Invalid alias for {path.name}")
        total += target.stat().st_size
        shutil.copy(target, path)


def stage(name, version, target, root):
    slug = name.lower()
    mac = target.startswith("macos-")
    suffix = ".exe" if target.startswith("windows-") else ""
    if name == "ExeWiz":
        # Older kits included separate demonstration packages. ExeWiz
        # deliberately rejects nested archives in a native build tree.
        for demo in ("VisitCounter", "Orbit", "Orbit-Setup", "HelloWasi"):
            (root / (demo + ".ewz")).unlink(missing_ok=True)
    if name in CLI:
        command = root / (CLI[name] + suffix)
        if mac and not command.is_file():
            command = root / f"{name}.app" / "Contents" / "MacOS" / CLI[name]
        companion = root / ("ewz-cli" + suffix)
        if companion.exists() or not command.is_file():
            raise ValueError(f"Missing command or ambiguous companion for {name} on {target}")
        shutil.copyfile(command, companion)
        companion.chmod(0o755)
    bundle = root / f"{name}.app"
    if mac and bundle.is_dir():
        # Keep the publisher's executable, metadata, notices and resources together.
        return bundle.name

    basename = name if name in WINDOWS or name == "ExeWiz" else slug
    if name in ("CopyWiz", "ZipWiz"):
        basename += "-desktop"
    source = root / (basename + suffix)
    if not source.is_file():
        raise ValueError(f"Missing desktop entry {source.name} on {target}")
    if name in DESKTOP_COMMANDS:
        basename += "-desktop"
    if name == "ShellWiz":
        basename += "-Preview"
    binary = root / (basename + suffix)
    if binary != source:
        if binary.exists():
            raise ValueError(f"Ambiguous desktop entry {binary.name}")
        source.rename(binary)
    binary.chmod(0o755)
    if not mac:
        return binary.name

    # Flat macOS CLI archives contain real Mach-O desktop builds. ExeWiz
    # requires an .app with an explicit CFBundleExecutable to launch via Finder.
    contents = bundle / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    binary.rename(contents / "MacOS" / binary.name)
    with (contents / "Info.plist").open("xb") as f:
        plistlib.dump({
            "CFBundleExecutable": binary.name,
            "CFBundleIdentifier": f"com.batchrouter.{slug}.desktop",
            "CFBundleName": name,
            "CFBundleDisplayName": name,
            "CFBundlePackageType": "APPL",
            "CFBundleVersion": version,
            "CFBundleShortVersionString": version,
            "NSHighResolutionCapable": True,
        }, f)
    return bundle.name


def build(name, pin, ewiz, output, cache=None):
    with tempfile.TemporaryDirectory(prefix="wiz-offline-") as directory:
        work = Path(directory)
        version = pin["version"].removeprefix("v")
        recipe = {"id": "com.batchrouter." + name.lower(), "name": name,
                  "version": version, "mode": "install", "sources": []}
        for target, asset in sorted(pin["targets"].items()):
            archive = fetch(name, pin["version"], asset, work, cache)
            root = work / target
            extract(archive, root)
            entry = stage(name, version, target, root)
            recipe["sources"].append({"target": target, "root": target, "entry": entry})

        path = work / "recipe.json"
        path.write_text(json.dumps(recipe), encoding="utf-8")
        package = output / f"{name}-Setup.ewz"
        command = [ewiz, "pack", str(path), "--output", str(package), "--test"]
        if pin["targets"].keys() != TARGETS:
            command.append("--platform-specific")
        subprocess.run(command, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ewiz", required=True, help="ExeWiz CLI 0.5.0 or later")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cache", type=Path, help="Read verified inputs from PRODUCT/vVERSION/FILE")
    parser.add_argument("products", nargs="*", help="Default to all products")
    args = parser.parse_args()
    pins = json.loads((BASE / "releases.json").read_bytes())
    validate(pins)
    args.output.mkdir(exist_ok=True, parents=True)
    for name in args.products or pins:
        if name not in pins:
            parser.error(f"No pinned release for {name}")
        pin = pins[name]
        print(f"Packaging {name} {pin['version']}", flush=True)
        build(name, pin, args.ewiz, args.output, args.cache)


if __name__ == "__main__":
    main()
