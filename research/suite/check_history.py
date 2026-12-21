"""Verify historical EWZ builds and optionally exercise them on this host."""
import argparse
from pathlib import Path
import re

import check_install
import history


def references(pins, path=history.BASE / "history-SHA256SUMS"):
    expected = {f"{name}/{tag}/{history.identity(name, tag)}-Setup.ewz" for name, tag in pins}
    refs = {}
    for line in path.read_text(encoding="ascii").splitlines():
        digest, file = line.split()
        if file in refs or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid digest or duplicate entry for {file}")
        refs[file] = digest
    if refs.keys() != expected:
        raise ValueError("Installer digests and historical release pins disagree")
    return refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("releases", nargs="+", help="PRODUCT/vVERSION, or all")
    parser.add_argument("--install", type=Path, metavar="EWIZ", help="Use this trusted runner for lifecycle tests")
    args = parser.parse_args()
    base = args.directory.resolve(strict=True)
    pins = history.load()
    refs = references(pins)
    selected = list(pins) if args.releases == ["all"] else [tuple(r.split("/")) for r in args.releases]
    if set(selected) - set(pins):
        parser.error("Choose a release from history.tsv")
    runner = args.install.resolve(strict=True) if args.install else None
    for name, tag in selected:
        display = history.identity(name, tag)
        file = f"{name}/{tag}/{display}-Setup.ewz"
        package = base / file
        targets = history.targets(name, tag)
        web = name in history.RESOURCES or targets == {"site"}
        if runner and (web or check_install.host() in targets):
            check_install.check(runner, package, display, tag[1:], refs[file],
                                cli=not web and name not in history.apps.WINDOWS)
        elif check_install.digest(package) != refs[file]:
            raise ValueError(f"Bad checksum for {file}")
        else:
            print(f"PASS {file} checksum only", flush=True)


if __name__ == "__main__":
    main()
