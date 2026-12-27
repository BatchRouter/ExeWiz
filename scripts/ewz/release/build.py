"""Add an EWZ to a freshly assembled release without launching any app code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package_apps as apps
import history


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_files(directory, manifest):
    entries = list(directory.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in entries):
        raise ValueError("Expected ordinary release files")
    hashes = {}
    for line in (directory / manifest).read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9_.-]*)", line)
        if not match or match[2] == manifest or match[2] in hashes:
            raise ValueError("Malformed or duplicate release checksum")
        hashes[match[2]] = match[1]
    if set(hashes) | {manifest} != {p.name for p in entries}:
        raise ValueError("Release directory differs from its checksum list")
    for name, sha in hashes.items():
        if digest(directory / name) != sha:
            raise ValueError(f"Incorrect checksum for {name}")
    return hashes


def version_from_cargo(path, tag):
    with path.open("rb") as stream:
        cargo = tomllib.load(stream)
    version = cargo.get("package", {}).get("version")
    if version is None or version == {"workspace": True}:
        version = cargo["workspace"]["package"]["version"]
    return check_version(version, tag)


def check_version(version, tag):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or (tag and tag != "v" + version):
        raise ValueError("Invalid version or tag differs from the package version")
    return version


def resource_files(product, version, hashes):
    resources = {
        "CoreWiz": {"mounts": f"wiz-mounts-{version}.crate"},
        "DesignWiz": {"site": f"DesignWiz-gallery-{version}.zip"},
        "DocWiz": {"site": f"docwiz-v{version}.zip"},
    }[product]
    required = set(resources.values())
    if product == "DesignWiz":
        required.update({f"Wiz-Sunset-{version}.zip", f"batchrouter-designwiz-{version}.tgz"})
    if set(hashes) != required:
        raise ValueError(f"Expected {sorted(required)} for {product}")
    return resources


def assemble(product, directory, version, *, kit_cache=None):
    pins = json.loads((apps.BASE / "releases.json").read_bytes())
    apps.validate(pins)
    check_version(version, None)
    resource = product in history.RESOURCES
    if not resource:
        pin = pins[product]
    setup = f"{product}-Setup.ewz"
    manifest = "SHA256SUMS.txt" if product == "SpaceWiz" else "SHA256SUMS"
    hashes = checked_files(directory, manifest)
    if any(name.lower().endswith((".ewz", ".ewiz")) for name in hashes):
        raise ValueError("Refusing to replace an existing installer")
    with tempfile.TemporaryDirectory(dir=directory.parent) as temp:
        work = Path(temp)
        archive_dir = work / product / ("v" + version)
        archive_dir.mkdir(parents=True)
        targets = {}
        # The catalog supplies the filename conventions, never the app bytes.
        if resource:
            files = resource_files(product, version, hashes)
        else:
            files = {target: template["file"].replace(pin["version"][1:], version)
                     for target, template in pin["targets"].items()}
        for target, file in files.items():
            src = directory / file
            if file not in hashes or not 0 < src.stat().st_size < apps.LIMIT:
                raise ValueError(f"Missing or invalid {target} release archive: {file}")
            os.link(src, archive_dir / file)
            targets[target] = dict(file=file, size=src.stat().st_size, sha256=hashes[file])
        kit = pins["ExeWiz"]
        tool = apps.fetch("ExeWiz", kit["version"], kit["targets"]["linux-x64"], work, kit_cache)
        apps.extract(tool, work / "kit")
        if resource:
            checksums = archive_dir / manifest
            os.link(directory / manifest, checksums)
            targets["checksums"] = dict(file=manifest, size=checksums.stat().st_size,
                                        sha256=digest(checksums))
            package = history.build(product, "v" + version, targets, work / "kit/ewiz",
                                    work / "packages", work, work / "tools")
            os.link(package, work / setup)
        else:
            apps.build(product, dict(version="v" + version, targets=targets),
                       work / "kit/ewiz", work, work)
        hashes[setup] = digest(work / setup)
        updated = work / manifest
        updated.write_bytes("".join(f"{sha}  {name}\n" for name, sha in sorted(hashes.items())).encode("ascii"))
        os.link(work / setup, directory / setup)
        try:
            os.replace(updated, directory / manifest)
        except OSError:
            (directory / setup).unlink()
            raise
    if checked_files(directory, manifest) != hashes:
        raise ValueError("Release changed during packaging")
    print(f"{hashes[setup]}  {setup}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--kit-cache", type=Path, help="Local archive cache for the pinned Linux packager")
    args = parser.parse_args()
    tag = os.environ["GITHUB_REF_NAME"] if os.environ.get("GITHUB_REF_TYPE") == "tag" else None
    if args.product == "DesignWiz":
        version = check_version(json.loads(Path("package.json").read_bytes())["version"], tag)
    else:
        version = version_from_cargo(Path("Cargo.toml"), tag)
    assemble(args.product, args.directory.resolve(strict=True), version, kit_cache=args.kit_cache)


if __name__ == "__main__":
    main()
