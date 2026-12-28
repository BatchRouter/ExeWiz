"""Compare complete desktop application files before packaging or signing.

Run on the directory produced by orbit.py desktop. Offline verification only
reads artifact files and never loads native code or normalizes differences.
"""
import argparse
from pathlib import Path
import json

from orbit_build_checks import fingerprint, native_target, require, verify_archive, write_json
from qualify_orbit import pinned, unique


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def compare(folder, pin):
    sources = read(folder / "direct/sources.json")
    require(sources == read(folder / "packaged/sources.json"), "Different source inventories")
    verify_archive(folder / "Orbit-cpp.ewz", sources, pin)
    trees = {}
    for side in ("direct", "packaged"):
        current = folder / side
        tree = current / "app"
        require(tree.is_dir() and not tree.is_symlink(), "Invalid app tree")
        files = fingerprint(tree)
        name = "orbit.exe" if "orbit.exe" in files else "orbit"
        target = native_target((tree / name).read_bytes())
        require(read(current / "native.json") == dict(name=name, target=target, sha256=files[name]),
                f"Wrong {side} executable identity")
        if target.startswith("windows-"):
            require(name == "orbit.exe" and "orbit_extension.dll" in files, "Missing Windows image")
        else:
            require(target.startswith("linux-") and name == "orbit" and "liborbit_extension.so" in files,
                    "Missing Linux image")
        require(all("assets/" + item in files for item in ("limit.txt", "orbit.fs", "orbit.vs", "planet.png")),
                "Incomplete application assets")
        trees[side] = files
    direct, packaged = trees.values()
    changed = sorted(name for name in direct.keys() | packaged.keys() if direct.get(name) != packaged.get(name))
    return dict(package_sha256=pin, files=trees, differences=changed)


def verify(folder, pin):
    result = compare(folder, pin)
    require(result == read(folder / "reproducibility.json"), "Desktop file comparison changed")
    require(not result["differences"], f"Different application files: {result['differences']}")
    return len(result["files"]["direct"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    pin = pinned()
    result = compare(folder, pin)
    write_json(folder / "reproducibility.json", result)
    print(f"{verify(folder, pin)} identical application files from {pin}")


if __name__ == "__main__":
    main()
