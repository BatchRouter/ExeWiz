#!/usr/bin/env python3
"""Stage and transport exports produced by a game engine. Python 3.12+."""
import argparse
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

ENTRIES = {
    "windows-x64": "Game.exe",
    "windows-arm64": "Game.exe",
    "linux-x64": "Game",
    "linux-arm64": "Game",
    "macos-x64": "Game.app",
    "macos-arm64": "Game.app",
}
PORTABLE = re.compile(r"[ -~]+")
MAX_FILES = 20_000
MAX_FILE = 2 * 1024**3
MAX_TOTAL = 16 * 1024**3
DEVICE = re.compile(r"(?i)(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)")


def relative_path(value):
    parts = value.split("/")
    if (
        len(parts) > 32
        or len(value) > 240
        or any(
            part in ("", ".", "..")
            or not PORTABLE.fullmatch(part)
            or part.endswith((".", " "))
            or re.search(r'[<>:"\\|?*]', part)
            or DEVICE.match(part)
            for part in parts
        )
    ):
        raise ValueError(f"Unportable export path: {value!r}")
    return PurePosixPath(*parts)


def linked(path):
    return path.is_symlink() or path.is_junction()


def verify_tree(root):
    if not root.is_dir() or linked(root):
        raise ValueError(f"Export must be a regular directory: {root}")
    seen = set()
    count = total = 0

    def on_error(error):
        raise error

    for folder, dirs, files in os.walk(root, onerror=on_error):
        for name in dirs + files:
            child = Path(folder, name)
            relative = child.relative_to(root).as_posix()
            relative_path(relative)
            folded = relative.lower()
            if folded in seen:
                raise ValueError(f"Case-insensitive path collision: {relative}")
            seen.add(folded)
            mode = child.lstat().st_mode
            if linked(child) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError(f"Use regular files and directories: {relative}")
            if stat.S_ISREG(mode):
                size = child.stat().st_size
                count += 1
                total += size
                if size > MAX_FILE or count > MAX_FILES or total > MAX_TOTAL:
                    raise ValueError("This export exceeds an ExeWiz package limit")
                if child.suffix.lower() in {".ewz", ".ewiz", ".ewiz-key"}:
                    raise ValueError(f"Remove nested packages or private keys: {relative}")
    if not count:
        raise ValueError(f"Export folder is empty: {root}")


def check_entry(root, target, entry):
    path = root / relative_path(entry)
    if target.startswith("macos-"):
        if path.suffix != ".app" or not path.is_dir() or not (path / "Contents" / "Info.plist").is_file():
            raise ValueError("macOS needs an unpacked .app with Contents/Info.plist")
    elif not path.is_file() or (target.startswith("windows-") and path.suffix.lower() != ".exe"):
        raise ValueError(f"Missing native entry for {target}: {entry}")


def require_slot(stage, target):
    destination = stage / target
    marker = stage / (target + ".entry")
    if any(os.path.lexists(path) for path in (destination, marker)):
        raise FileExistsError(f"Stage already has {target}. Choose a fresh stage or remove that export yourself.")
    return destination, marker


def publish_export(source, stage, target, entry):
    verify_tree(source)
    check_entry(source, target, entry)
    stage.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ewiz-stage-", dir=stage) as work:
        copy = Path(work, "export")
        shutil.copytree(source, copy)
        verify_tree(copy)
        destination, marker = require_slot(stage, target)
        copy.rename(destination)
        with marker.open("x", encoding="ascii", newline="\n") as marker_file:
            marker_file.write(entry + "\n")
    print(f"Staged {target}: {destination / entry}")


def godot_export(command):
    project = command.project.resolve()
    stage_root = command.stage.resolve()
    if not (project / "project.godot").is_file():
        raise ValueError(f"No project.godot in {project}")
    if stage_root.is_relative_to(project):
        raise ValueError("Choose a stage outside the Godot project")
    require_slot(stage_root, command.target)
    entry = ENTRIES[command.target]
    with tempfile.TemporaryDirectory(prefix="exewiz-godot-") as work:
        export = Path(work) / "export"
        export.mkdir()
        result = subprocess.run(
            [command.godot, "--headless", "--path", str(project), "--export-release",
             command.preset or command.target, str(export / entry)],
            check=False,
        )
        if result.returncode:
            raise ValueError(f"Godot export failed with exit status {result.returncode}")
        publish_export(export, stage_root, command.target, entry)


def package_slice(command):
    root, target = command.stage.resolve(), command.target
    source = root / target
    marker = root / f"{target}.entry"
    if linked(marker) or not marker.is_file() or marker.stat().st_size > 242:
        raise ValueError(f"Missing valid entry marker: {marker}")
    entry = marker.read_text(encoding="ascii").rstrip("\r\n")
    verify_tree(source)
    check_entry(source, target, entry)
    output = command.output.resolve()
    if output.parent == source or source in output.parents:
        raise ValueError("Write the archive outside the target directory")
    with output.open("xb") as archive_file:
        with tarfile.open(fileobj=archive_file, mode="w") as archive:
            archive.add(source, arcname=target)
            archive.add(marker, arcname=marker.name)


def collect_slice(command):
    root, target = command.stage.resolve(), command.target
    require_slot(root, target)
    marker_name = f"{target}.entry"
    archive_path = command.archive
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ewiz-collect-", dir=root) as work:
        with tarfile.open(archive_path, mode="r|") as archive:
            seen = set()
            total = 0
            for member in archive:
                relative = relative_path(member.name)
                folded = member.name.lower()
                if (
                    (relative.parts[0] != target and member.name != marker_name)
                    or (member.name == marker_name and (not member.isfile() or member.size > 242))
                    or not (member.isfile() or member.isdir())
                    or folded in seen
                    or len(seen) >= 2 * MAX_FILES + 2
                    or not 0 <= member.size <= MAX_FILE
                ):
                    raise ValueError(f"Invalid staged archive member: {member.name!r}")
                seen.add(folded)
                total += member.size
                if total > MAX_TOTAL:
                    raise ValueError("The archive exceeds an ExeWiz package limit")
                archive.extract(member, work, filter="data")
        marker = Path(work, marker_name)
        if not marker.is_file():
            raise ValueError(f"The archive has no {marker_name}")
        publish_export(Path(work, target), root, target, marker.read_text(encoding="ascii").rstrip("\r\n"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action, purpose in (
        ("stage", "Copy an existing engine export"),
        ("godot", "Run one Godot export preset and stage its output"),
        ("archive", "Archive one staged target, preserving executable mode"),
        ("collect", "Validate and import one archived target"),
    ):
        options = commands.add_parser(action, help=purpose)
        options.add_argument("--target", choices=ENTRIES, required=True)
        options.add_argument("--stage", type=Path, required=True)
        if action == "stage":
            options.add_argument("--source", type=Path, required=True)
            options.add_argument("--entry", required=True)
        elif action == "godot":
            options.add_argument("--project", type=Path, default=Path.cwd())
            options.add_argument("--godot", default="godot")
            options.add_argument("--preset")
        elif action == "archive":
            options.add_argument("--output", type=Path, required=True)
        else:
            options.add_argument("--archive", type=Path, required=True)
    command = parser.parse_args()
    try:
        if command.action == "stage":
            source = command.source.absolute()
            if command.stage.resolve().is_relative_to(source.resolve()):
                raise ValueError("Choose a stage outside the export directory")
            publish_export(source, command.stage.resolve(), command.target, command.entry)
        elif command.action == "godot":
            godot_export(command)
        elif command.action == "archive":
            package_slice(command)
        else:
            collect_slice(command)
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
