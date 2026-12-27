"""Rebuild historical EWZ candidates from the original release bytes."""
import argparse
import csv
import hashlib
from html import escape
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile

import package_apps as apps

BASE = apps.BASE
CATALOG = BASE / "history.tsv"
TERMINAL_ONLY = {"BenchWiz", "CopyWiz", "GrepWiz", "HashWiz", "McpWiz", "WatchWiz"}
RESOURCES = {"CoreWiz", "DesignWiz", "DocWiz"}


def targets(name, tag):
    if name == "CoreWiz":
        # The controls are in DesignWiz since 0.4.0.
        return {"ui", "mounts"} if tag.startswith(("v0.1.", "v0.2.", "v0.3.")) else {"mounts"}
    if name in RESOURCES or (name == "StartWiz" and tag.startswith("v0.1.")):
        return {"site"}
    if name == "StartWiz":
        return apps.TARGETS | {"site"}
    if (name, tag) in {("SearchWiz", "v0.1.0"), ("ExeWiz", "v0.4.0")}:
        return {"windows-x64", "linux-x64"}
    if name == "CopyWiz" and tag.startswith("v0.2."):
        return apps.TARGETS - {"windows-arm64"}
    return apps.platforms(name)


def load(path=CATALOG):
    pins = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for record in csv.DictReader(stream, delimiter="\t"):
            name, tag, role, file = (record[k] for k in ("product", "tag", "target", "file"))
            if (name not in apps.CLI.keys() | apps.WINDOWS | RESOURCES | {"StartWiz"}
                    or not re.fullmatch(r"v\d+\.\d+\.\d+", tag)
                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", file)
                    or not re.fullmatch("[0-9a-f]{64}", record["sha256"])
                    or not 0 < int(record["size"]) < apps.LIMIT):
                raise ValueError(f"Bad asset for {name} {tag}")
            entry = pins.setdefault((name, tag), {})
            if role in entry or any(row["file"] == file for row in entry.values()):
                raise ValueError(f"Duplicate asset for {name} {tag}")
            entry[role] = dict(file=file, size=int(record["size"]), sha256=record["sha256"])
    for (name, tag), rows in pins.items():
        if rows.keys() != targets(name, tag) | {"checksums"}:
            raise ValueError(f"Unexpected targets for {name} {tag}: {sorted(rows)}")
    return pins


def verified(name, tag, rows, work, cache):
    paths = {role: apps.fetch(name, tag, asset, work, cache) for role, asset in rows.items()}
    checksums = {}
    for line in paths.pop("checksums").read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        sha, file = line.split(maxsplit=1)
        file = file.removeprefix("*").removeprefix("./")
        if file in checksums or not re.fullmatch("[a-fA-F0-9]{64}", sha):
            raise ValueError(f"Invalid publisher checksum for {file}")
        checksums[file] = sha.lower()
    for role, path in paths.items():
        if checksums.get(path.name) != rows[role]["sha256"]:
            raise ValueError(f"Publisher digest mismatch for {path.name}")
    return paths


def helper(tools, target, root, entry):
    system, cpu = target.replace("macos", "darwin").replace("x64", "amd64").split("-")
    tool = tools / f"{system}-{cpu}"
    if not tool.exists():
        env = dict(os.environ, GOOS=system, GOARCH=cpu, CGO_ENABLED="0", GOFLAGS="",
                   GOWORK="off", GOENV="off", GOTOOLCHAIN="local", GOPROXY="off")
        subprocess.run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags=-s -w",
                        "-o", tool, "main.go"], check=True, cwd=BASE / "terminal", env=env)
    binary = root / entry
    if binary.exists():
        raise ValueError(f"Existing launcher {entry}")
    shutil.copyfile(tool, binary)
    binary.chmod(0o755)
    go_root = subprocess.check_output(["go", "env", "GOROOT"], text=True).strip()
    shutil.copyfile(Path(go_root) / "LICENSE", root / "Go-LICENSE.txt")
    # The pinned digests cover these exact license bytes.
    shutil.copyfile(BASE / "terminal/LICENSE", root / "Launcher-LICENSE.txt")


def binary(root, app, command):
    for candidate in (root / command, root / f"{app}.app/Contents/MacOS" / command):
        if candidate.is_file():
            return candidate
    raise ValueError(f"Missing {command} in {app} package")


def native(name, tag, target, archive, root, tools, site):
    win = target.startswith("windows-")
    suffix = ".exe" if win else ""
    if name == "StartWiz":
        root.mkdir()
        shutil.copyfile(site / "LICENSE", root / "LICENSE")
        command = archive
    else:
        apps.extract(archive, root)
        if name in apps.WINDOWS:
            if name == "ShellWiz":
                binary(root, name, "ShellWiz.exe")
                helper(tools, target, root, "wiz-preview.exe")
                return "wiz-preview.exe"
            return apps.stage(name, tag[1:], target, root)
        if name in {"ZipWiz", "ExeWiz"}:
            return apps.stage(name, tag[1:], target, root)
        cmd = {"SpaceWiz": "spacewiz-scan", "SearchWiz": "searchwiz-cli",
               "FindWiz": "findwiz-cli", "CopyWiz": "cwz"}.get(name, name.lower())
        command = binary(root, name, cmd + suffix)
    companion = root / ("ewz-cli" + suffix)
    if companion.exists():
        raise ValueError("Unexpected CLI companion in original archive")
    shutil.copyfile(command, companion)
    companion.chmod(0o755)
    if name not in TERMINAL_ONLY | {"StartWiz"}:
        if target.startswith("macos-"):
            if not (root / f"{name}.app/Contents/Info.plist").is_file():
                raise ValueError(f"Missing {name} bundle")
            return name + ".app"
        desktop = binary(root, name, name.lower() + suffix)
        desktop.chmod(0o755)
        return desktop.name
    entry = ("wiz-picker" if name == "StartWiz" else "wiz-terminal") + suffix
    helper(tools, target, root, entry)
    if not target.startswith("macos-"):
        return entry
    # Finder launches the bundle. Terminal opens the adjacent console program.
    contents = root / (name + ".app") / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    shutil.copy(root / entry, contents / "MacOS" / entry)
    with (contents / "Info.plist").open("xb") as f:
        plistlib.dump({"CFBundleExecutable": entry, "CFBundleIdentifier": f"com.batchrouter.{name.lower()}.archive",
                       "CFBundleName": name, "CFBundlePackageType": "APPL",
                       "CFBundleVersion": tag[1:], "CFBundleShortVersionString": tag[1:]}, f)
    return name + ".app"


def web(name, tag, paths, root):
    if name == "CoreWiz":
        root.mkdir()
        html = ['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
                f'<title>CoreWiz {tag}</title><style>body{{font:17px/1.6 system-ui;max-width:65rem;margin:5% auto;padding:1rem}}'
                'pre{overflow:auto;background:#edf3f7;padding:1rem}summary{cursor:pointer}a{color:#115a87}</style>',
                f'<h1>CoreWiz {tag}</h1><p>Browse the Rust source offline or save the original Cargo packages.</p>']
        for role, asset in sorted(paths.items()):
            apps.extract(asset, root / role)
            source = root / role / asset.stem
            shutil.copyfile(asset, root / asset.name)
            html.append(f'<h2>wiz-{role}</h2><p><a download href="{asset.name}">{asset.name}</a> · '
                        f'<a href="{role}/{asset.stem}/LICENSE">License</a></p>')
            for rust in sorted((source / "src").rglob("*.rs")):
                html.append(f'<details><summary>{escape(str(rust.relative_to(source)))}</summary>'
                            f'<pre>{escape(rust.read_text(encoding="utf-8"))}</pre></details>')
        (root / "index.html").write_text("\n".join(html), encoding="utf-8")
    else:
        apps.extract(paths["site"], root)
    if name in {"DocWiz", "StartWiz"}:
        # A file: URL ending in a slash would open a directory listing.
        for page in root.rglob("*.html"):
            text = page.read_text(encoding="utf-8")
            text = re.sub(r'(href=")((?:\.{1,2}/|[\w-]+/)+)(?=["#?])', r'\1\2index.html', text)
            page.write_text(text, encoding="utf-8")
        if name == "DocWiz":
            return "site/index.html"
    return "index.html"


def identity(name, tag):
    return "FindWiz" if name == "SearchWiz" and tag.startswith(("v0.1.", "v0.2.")) else name


def build(name, tag, rows, ewiz, out, cache, tools):
    display = identity(name, tag)
    candidate = out / name / tag / (display + "-Setup.ewz")
    sums = candidate.parent / "SHA256SUMS"
    for output in (candidate, sums):
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
    candidate.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=candidate.parent) as temp:
        work = Path(temp)
        paths = verified(name, tag, rows, work, cache)
        sources = []
        if name in RESOURCES or paths.keys() == {"site"}:
            entry = web(name, tag, paths, work / "web")
            sources.append(dict(target="web", root="web", entry=entry))
        else:
            site = work / "site"
            if "site" in paths:
                apps.extract(paths.pop("site"), site)
            for target, path in sorted(paths.items()):
                entry = native(display, tag, target, path, work / target, tools, site)
                sources.append(dict(target=target, root=target, entry=entry))
        recipe = dict(id="com.batchrouter." + display.lower(), name=display, version=tag[1:],
                      mode="install", sources=sources)
        manifest = work / "recipe.json"
        manifest.write_text(json.dumps(recipe), encoding="utf-8")
        packed = work / candidate.name
        command = [ewiz, "pack", manifest, "--output", packed, "--test"]
        if sources[0]["target"] != "web" and len(sources) < 6:
            command.append("--platform-specific")
        subprocess.run(command, check=True)
        with packed.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        checksum = work / "SHA256SUMS"
        checksum.write_text(f"{digest}  {candidate.name}\n", encoding="ascii")
        os.link(packed, candidate)
        try:
            os.link(checksum, sums)
        except OSError:
            candidate.unlink()
            raise
        return candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ewiz", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("releases", nargs="+", help="PRODUCT/vVERSION, or all")
    args = parser.parse_args()
    pins = load()
    selected = list(pins) if args.releases == ["all"] else [tuple(r.split("/")) for r in args.releases]
    if set(selected) - set(pins):
        parser.error("Choose a release from history.tsv")
    with tempfile.TemporaryDirectory() as temp:
        for name, tag in selected:
            print(f"Building {name} {tag}", flush=True)
            print(build(name, tag, pins[name, tag], args.ewiz.resolve(strict=True),
                        args.output.resolve(), args.cache, Path(temp)), flush=True)


if __name__ == "__main__":
    main()
