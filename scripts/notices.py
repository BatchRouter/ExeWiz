#!/usr/bin/env python3
"""Refresh the preview dependency inventory and license texts from Cargo's cache."""

import argparse
from collections import defaultdict
import os
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
CARGO_HOME = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
TARGETS = (
    "x86_64-pc-windows-gnu",
    "x86_64-pc-windows-msvc",
    "x86_64-unknown-linux-gnu",
    "x86_64-apple-darwin",
    "aarch64-apple-darwin",
    "aarch64-pc-windows-msvc",
    "aarch64-unknown-linux-gnu",
)
CRATE = re.compile(r"([\w-]+) v([\w.+-]+)(?: \((https://[^)]+)\))?(?: \(proc-macro\))?")
LICENSE_FILE = re.compile(r"(license|licence|notice|copying|copyright|unlicense)(?:$|[-_.])", re.I)
EMBEDDED_LICENSES = {
    "epaint_default_fonts": [
        "fonts/Hack-Regular.txt", "fonts/OFL.txt", "fonts/UFL.txt",
        "fonts/emoji-icon-font-mit-license.txt",
    ],
    "ring": [
        "src/polyfill/once_cell/LICENSE-APACHE",
        "src/polyfill/once_cell/LICENSE-MIT",
        "third_party/fiat/LICENSE",
    ],
    "rfd": ["src/backend/xdg_desktop_portal/window_identifier/LICENSE"],
    "tracing-core": ["src/spin/LICENSE"],
    "wayland-protocols": ["protocols/COPYING"],
    "wayland-protocols-plasma": ["plasma-wayland-protocols/COPYING.LIB"],
    "wiz-ui": ["fonts/Inter-LICENSE.txt"],
    "zstd-sys": ["zstd/LICENSE"],
}
# The crate omits its upstream license text. The addenda or ExeWiz's
# Apache-2.0 LICENSE supply it. Recheck these when updating the dependencies.
MISSING_LICENSE_FILES = {
    "accesskit", "accesskit_atspi_common", "accesskit_consumer", "accesskit_macos",
    "accesskit_unix", "accesskit_windows", "accesskit_winit", "block2",
    "clipboard-win", "dispatch", "dispatch2", "ecolor", "eframe", "egui",
    "egui-wgpu", "egui-winit", "egui_glow", "emath", "epaint", "epaint_default_fonts",
    "gl_generator", "hexf-parse", "khronos_api", "mlua-sys", "objc-sys", "objc2",
    "objc2-app-kit", "objc2-core-foundation", "objc2-core-graphics",
    "objc2-encode", "objc2-foundation", "profiling", "wasmi",
    "wasmi_collections", "wasmi_core", "wasmi_ir", "wasmi_wasi", "wasmparser",
    "wast", "winapi-x86_64-pc-windows-gnu",
}


def sources() -> dict[tuple[str, str, str, str], list[int]]:
    packages = defaultdict(list)
    for number, target in enumerate(TARGETS, start=1):
        result = subprocess.check_output(
            ["cargo", "tree", "--offline", "--locked", "--target", target,
             "--edges", "normal,build", "--prefix", "none", "--format", "{p} | {l}"],
            cwd=ROOT, encoding="utf-8",
        )
        for line in result.splitlines()[1:]:
            package, license_id = line.removesuffix(" (*)").split(" | ")
            match = CRATE.fullmatch(package)
            if not match:
                raise ValueError(f"Unrecognized dependency from Cargo: {package}")
            name, version, git_url = match.groups()
            if name in ("wiz-base", "wiz-ui"):
                license_id = "Apache-2.0"
            key = name, version, git_url or "", license_id
            if number not in packages[key]:
                packages[key].append(number)
    return packages


def license_files(name: str, version: str, git_url: str) -> list[Path]:
    if git_url:
        repository, revision = git_url.split("?rev=", 1)
        commit = revision.split("#", 1)[0]
        repo_name = repository.rsplit("/", 1)[-1].removesuffix(".git").lower()
        checkout, = (CARGO_HOME / "git/checkouts").glob(f"{repo_name}-*/{commit[:7]}")
        if name == "winit":
            return [checkout / "third-party/winit/LICENSE"]
        directory = checkout / "crates" / name.removeprefix("zipwiz-")
        files = [checkout / "LICENSE"]
        notice = directory / "NOTICE" if name == "wiz-ui" else checkout / "NOTICE"
        # CoreWiz has no NOTICE file for wiz-base to carry along.
        if name != "wiz-base":
            files.append(notice)
    else:
        directory, = (CARGO_HOME / "registry/src").glob(f"*/{name}-{version}")
        files = sorted(
            path for path in directory.iterdir()
            if path.is_file() and LICENSE_FILE.match(path.name)
        )
        if not files and name not in MISSING_LICENSE_FILES:
            raise ValueError(f"No license file for {name} {version}; review the upstream source")
    files.extend(directory / path for path in EMBEDDED_LICENSES.get(name, []))
    return files


def generate() -> dict[str, str]:
    inventory = [
        "ExeWiz preview dependency inventory",
        "Generated from cargo tree --locked with default features and normal/build edges.",
        "The union includes build-time packages. Target graphs do not identify which",
        "object files the linker keeps. Package license expressions are upstream metadata.",
        "",
        *(f"  {number}  {target}" for number, target in enumerate(TARGETS, start=1)),
        "",
        "Package | Version | Declared license | Targets | Source",
    ]
    text_credits = defaultdict(list)
    for (name, version, git_url, license_id), targets in sorted(sources().items()):
        if git_url:
            repository, revision = git_url.split("?rev=", 1)
            source = f"{repository.removesuffix('.git')}/tree/{revision.split('#', 1)[0]}"
        else:
            source = f"https://crates.io/crates/{name}/{version}"
        inventory.append(
            f"{name} | {version} | {license_id} | {','.join(map(str, targets))} | {source}"
        )
        for path in license_files(name, version, git_url):
            lines = path.read_text(encoding="utf-8-sig").splitlines()
            license_text = "\n".join(line.rstrip() for line in lines).strip()
            if not license_text:
                raise ValueError(f"Empty license file for {name} {version}: {path.name}")
            text_credits[license_text].append(f"{name} {version} ({path.name})")
    licenses = [
        "ExeWiz preview dependency licenses",
        "Identical upstream texts are reproduced once with all relevant credits.",
        "See upstream-license-addenda.txt for additional attribution and license texts.",
    ]
    for text, credits in text_credits.items():
        licenses.extend(["", "=" * 72, *credits, "", text])
    return {
        "dependency-versions.txt": "\n".join(inventory) + "\n",
        "dependency-licenses.txt": "\n".join(licenses) + "\n",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the committed texts")
    args = parser.parse_args()
    for filename, text in generate().items():
        path = ROOT / "notices" / filename
        if args.check:
            if path.read_text(encoding="utf-8") != text:
                raise SystemExit(f"{filename} is stale; run python scripts/notices.py")
        else:
            path.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
