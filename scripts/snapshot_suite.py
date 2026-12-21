"""Reproduce the offline suite records from one immutable CoreWiz revision."""

import argparse
import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

REVISION = "b9b13f230340112d6d13930b71ea4bb2deb8dd27"
SOURCE = f"https://github.com/BatchRouter/CoreWiz/blob/{REVISION}/"
OUTPUT = Path(__file__).resolve().parents[1] / "research" / "suite"
FILES = {
    "scripts/ewz/collection.py": "collection.py",
    "scripts/ewz/collection.html": "collection.html",
    "scripts/ewz/audit.py": "audit.py",
    "scripts/ewz/check_history.py": "check_history.py",
    "scripts/ewz/history.py": "history.py",
    "scripts/ewz/terminal/main.go": "terminal-main.go",
    ".github/workflows/ewz-collection.yml": "ewz-collection.yml",
    ".fleet/wiz-goal.md": "goal.md",
    "docs/wiz-audit.md": "audit.md",
    "docs/ewz-coverage.md": "published.md",
    "docs/ewz-candidates.md": "candidates.md",
    "scripts/ewz/check_install.py": "check_install.py",
    "scripts/ewz/desktop.py": "desktop.py",
    "scripts/ewz/desktop.ps1": "desktop.ps1",
    "scripts/ewz/desktop.swift": "desktop.swift",
    "scripts/ewz/software_graphics.py": "software_graphics.py",
    "scripts/ewz/package_apps.py": "package_apps.py",
    "scripts/ewz/releases.json": "releases.json",
    "scripts/ewz/README.md": "packaging.md",
    "scripts/ewz/candidate-SHA256SUMS": "candidate-SHA256SUMS",
    "scripts/ewz/history-SHA256SUMS": "history-SHA256SUMS",
    "scripts/ewz/history.tsv": "history.tsv",
    "examples/desktop/README.md": "mount-inspector.md",
    "research/cli/README.md": "benchmarks.md",
    "research/cli/compare.py": "compare.py",
    "research/cli/linux-x64.json": "cli-linux-x64.json",
    "repositories.json": "repositories.json",
    "LICENSE": "CoreWiz-LICENSE",
}


def snapshot(repo, source):
    data = subprocess.check_output(["git", "-C", repo, "show", f"{REVISION}:{source}"])
    if not source.endswith(".md"):
        return data

    def redirect(match):
        ref = urlsplit(match[1])
        if ref.scheme or not ref.path:
            return match[0]
        dest = posixpath.normpath(
            posixpath.join(posixpath.dirname(source), unquote(ref.path))
        )
        target = FILES.get(dest, SOURCE + dest)
        return "](" + target + ("#" + ref.fragment if ref.fragment else "") + ")"

    heading, body = data.decode("utf-8").split("\n", 1)
    note = (
        f"Snapshot of [CoreWiz {REVISION[:7]}]({SOURCE}{source}) on 21 December 2026. "
        "Links point to local copies where available. Run commands from CoreWiz.\n"
    )
    return (heading + "\n\n" + note + re.sub(r"\]\(([^)]+)\)", redirect, body)).encode(
        "utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corewiz", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for origin, filename in FILES.items():
        dest = OUTPUT / filename
        expected = snapshot(args.corewiz, origin)
        if args.check:
            if dest.read_bytes() != expected:
                raise SystemExit(f"{filename} differs from {origin} at {REVISION}")
        else:
            OUTPUT.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(expected)
    print(f"Verified {len(FILES)} suite records from CoreWiz {REVISION}")
