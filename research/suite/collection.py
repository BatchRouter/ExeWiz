"""Rebuild or stage a versioned Wiz installer collection without running its apps."""
import argparse
import csv
import hashlib
from html import escape
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import audit
import check_history
import history
import package_apps as apps

# Original StartWiz bootstrap releases. These launch a setup program, not a pinned app.
SETUPS = {
    "v0.2.14": (23837161, "22f6d513c21e9c3507d1ab4d4b4ae939136881eadc643a0a2095e7f43b0417d2"),
    "v0.2.13": (23795169, "bcb9b9d8892d20706a2fc8b8e1bc3c90cf05c5409b3227ae3c48097bba8af419"),
    "v0.2.11": (23570178, "c67785f094007d71e0d782b302df3a35af58d2de095421cf64f3933b0cba8b76"),
}
BASE = apps.BASE
LEDGER = BASE.parents[1] / "docs/ewz-coverage.md"


def published(ledger):
    rows = {}
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ["):
            continue
        label, channel, frozen, attachments = (part.strip() for part in line.split("|")[1:-1])
        match = re.fullmatch(r"\[([a-zA-Z]+Wiz) (v\d+\.\d+\.\d+)\]\(https://github.com/BatchRouter/\1/releases/tag/\2\)", label)
        if not match or channel not in ("Stable", "Preview") or frozen not in ("Yes", "No"):
            raise ValueError(f"Invalid release row: {line}")
        name, tag = match.groups()
        if (name, tag) in rows:
            raise ValueError(f"Duplicate release: {label}")
        if name == "StartWiz" and tag in SETUPS:
            if "`StartWiz-Setup.ewz`" not in attachments:
                raise ValueError(f"Missing original setup for {tag}")
        elif attachments != "Missing":
            raise ValueError(f"Review the new EWZ attachment for {label}")
        rows[name, tag] = channel, frozen
    return rows


def catalog():
    current = json.loads((BASE / "releases.json").read_bytes())
    apps.validate(current)
    rows = published(LEDGER)
    older = history.load()
    refs = check_history.references(older)
    pins = {}
    for (name, tag), assets in older.items():
        display = history.identity(name, tag)
        key = f"{name}/{tag}/{display}-Setup.ewz"
        targets = history.targets(name, tag)
        web = name in history.RESOURCES or targets == {"site"}
        pins[name, tag] = ("Pages" if web else "App", {"web"} if web else targets - {"site"},
                           refs[key], assets)
    sums = {}
    for line in (BASE / "candidate-SHA256SUMS").read_text(encoding="ascii").splitlines():
        sha, file = line.split()
        if file in sums or not re.fullmatch("[0-9a-f]{64}", sha):
            raise ValueError("Invalid candidate checksums")
        sums[file] = sha
    if set(sums) != {f"{name}-Setup.ewz" for name in current}:
        raise ValueError("Candidate list does not match releases.json")
    for name, pin in current.items():
        targets = pin["targets"]
        pins[name, pin["version"]] = ("App", set(targets), sums[f"{name}-Setup.ewz"], targets)
    for tag, (size, sha) in SETUPS.items():
        asset = dict(file="StartWiz-Setup.ewz", size=size, sha256=sha)
        pins["StartWiz", tag] = ("Setup", apps.TARGETS, sha, {"setup": asset})
    if len(pins) != len(older) + len(current) + len(SETUPS) or pins.keys() != rows.keys():
        raise ValueError("Release ledger and pinned installer inventory disagree")
    return {key: (*rows[key], *pins[key]) for key in sorted(pins, key=lambda k: (
        k[0], tuple(-int(part) for part in k[1][1:].split("."))))}


def check_upstream(selection, *, complete):
    """Match the reviewed snapshot to release metadata without altering the ledger."""
    names = {name for name, _ in selection}
    if complete and names != {repo.split("/")[1] for repo in audit.projects()}:
        raise ValueError("The collection no longer covers the project inventory")
    found = set()
    for name in sorted(names):
        for release in audit.published(f"BatchRouter/{name}"):
            key = name, release["tag_name"]
            if key not in selection:
                if complete:
                    raise ValueError(f"Unreviewed release {key}")
                continue
            channel, frozen, kind, _, _, assets = selection[key]
            if (key in found or release["immutable"] != (frozen == "Yes")
                    or release["prerelease"] != (channel == "Preview")):
                raise ValueError(f"Changed release metadata for {key}")
            found.add(key)
            files = {a["name"]: a for a in release["assets"] if a["state"] == "uploaded"}
            if kind != "Setup" and any(n.lower().endswith((".ewz", ".ewiz")) for n in files):
                raise ValueError(f"Review the new EWZ attachment for {key}")
            for pin in assets.values():
                file = files.get(pin["file"])
                if (not file or file["size"] != pin["size"]
                        or file.get("digest") != "sha256:" + pin["sha256"]):
                    raise ValueError(f"Changed or missing release asset for {key}: {pin['file']}")
    if found != selection.keys():
        raise ValueError(f"Missing releases: {sorted(selection.keys() - found)}")
    print(f"Checked {len(found)} releases against GitHub", flush=True)


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file: {path.name}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, ewiz, name, tag, kind, targets, sha):
    if digest(path) != sha:
        raise ValueError(f"Installer digest mismatch for {path.name}")
    result = json.loads(subprocess.check_output([ewiz, "test", path, "--json"], timeout=600))
    info = result["report"]["info"]
    checks = result["report"]["results"]
    display = history.identity(name, tag)
    setup = kind == "Setup"
    identity = "com.batchrouter." + display.lower() + (".setup" if setup else "")
    if (result["ok"] is not True or result["executed"] is not False
            or info["id"] != identity or info["version"] != tag[1:] or info["digest"] != sha
            or info["name"] != display + (" Setup" if setup else "")
            or info["mode"] != ("run" if setup else "install")
            or sorted(info["targets"]) != sorted(targets)
            or sorted(c["target"] for c in checks) != sorted(targets)
            or any(not c["entry"] or c["files"] < 1 or c["bytes"] < 1 for c in checks)):
        raise ValueError(f"Unexpected installer test result for {path.name}")


def prepare(name, tag, kind, assets, work, tools, args):
    original = history.identity(name, tag) + "-Setup.ewz"
    if args.source:
        return args.source / name / tag / original
    if kind == "Setup":
        return apps.fetch(name, tag, assets["setup"], work, args.cache)
    if "checksums" in assets:
        return history.build(name, tag, assets, args.ewiz, work, args.cache, tools)
    apps.build(name, dict(version=tag, targets=assets), args.ewiz, work, args.cache)
    return work / original


def table(headings, rows):
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(headings.split())
    writer.writerows(rows)
    return stream.getvalue().encode()


def metadata(rows, inputs):
    files = {
        "installers.tsv": table("product release channel immutable kind targets file bytes sha256 source", rows),
        "inputs.tsv": table("product release role file bytes sha256 url", inputs),
    }
    template = (BASE / "collection.html").read_text(encoding="utf-8")
    links = []
    for name, tag, channel, _, kind, targets, file, size, sha, url in rows:
        links.append(f'<tr data-targets="{escape(targets)}"><th scope="row">{escape(name)}</th>'
                     f'<td><a href="{escape(url)}">{escape(tag)}</a></td><td>{channel}</td>'
                     f'<td>{kind}</td><td>{escape(targets.replace(",", ", "))}</td>'
                     f'<td><a href="{escape(file)}" download>{escape(file)}</a> · {size / 1048576:.1f} MiB'
                     f'<details><summary>SHA-256</summary><code>{sha}</code></details></td></tr>')
    files["index.html"] = template.replace("<!-- entries -->", "\n".join(links)).encode()
    sums = {r[6]: r[8] for r in rows}
    sums.update({name: hashlib.sha256(data).hexdigest() for name, data in files.items()})
    files["SHA256SUMS"] = "".join(f"{sha}  {name}\n" for name, sha in sorted(sums.items())).encode()
    return files


def assemble(dest, selection, args):
    rows, inputs = [], []
    with TemporaryDirectory() as tools:
        for (name, tag), (channel, frozen, kind, targets, sha, assets) in selection.items():
            filename = f"{name}-{tag}-Setup.ewz"
            path = dest / filename
            if not args.check:
                with TemporaryDirectory() as work:
                    source = prepare(name, tag, kind, assets, Path(work), Path(tools), args)
                    if source.is_symlink() or not source.is_file():
                        raise ValueError(f"Expected regular installer for {name} {tag}")
                    with source.open("rb") as src, path.open("xb") as dst:
                        shutil.copyfileobj(src, dst)
            verify(path, args.ewiz, name, tag, kind, targets, sha)
            release = f"https://github.com/BatchRouter/{name}/releases"
            rows.append((name, tag, channel, frozen, kind, ",".join(sorted(targets)),
                         filename, path.stat().st_size, sha, f"{release}/tag/{tag}"))
            for role, pin in sorted(assets.items()):
                inputs.append((name, tag, role, pin["file"], pin["size"], pin["sha256"],
                               f"{release}/download/{tag}/{pin['file']}"))
            print(f"Verified {name} {tag} ({len(targets)} targets)", flush=True)
    records = metadata(rows, inputs)
    for file, data in records.items():
        path = dest / file
        if args.check:
            if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
                raise ValueError(f"Unexpected {file}")
        else:
            path.write_bytes(data)
    if {p.name for p in dest.iterdir()} != set(records) | {r[6] for r in rows}:
        raise ValueError("Unexpected files in the collection")
    print(f"{len(rows)} installers, {len(inputs)} original assets, {sum(len(s[3]) for s in selection.values())} targets")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ewiz", required=True, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check-upstream", action="store_true",
                        help="Also compare every source asset with live GitHub release metadata using gh")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--source", type=Path, help="Reuse a PRODUCT/vVERSION/FILE candidate tree")
    mode.add_argument("--cache", type=Path, help="Rebuild from reviewed release downloads")
    mode.add_argument("--check", action="store_true", help="Verify an existing flat collection")
    parser.add_argument("releases", nargs="+", help="all, PRODUCT or PRODUCT/vVERSION")
    args = parser.parse_args()
    args.ewiz = args.ewiz.resolve(strict=True)
    pins = catalog()
    wanted = set(args.releases)
    valid = {name for name, _ in pins} | {"/".join(key) for key in pins}
    if wanted != {"all"} and not wanted <= valid:
        parser.error("Choose all, a known product, or an exact PRODUCT/vVERSION")
    selected = {k: v for k, v in pins.items() if "all" in wanted or k[0] in wanted or "/".join(k) in wanted}
    if args.check_upstream:
        check_upstream(selected, complete=wanted == {"all"})
    if args.check:
        assemble(args.output, selected, args)
    else:
        dest = args.output.absolute()
        if dest.exists() or dest.is_symlink():
            parser.error("Choose a new output directory")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=dest.parent) as temp:
            stage = Path(temp) / "collection"
            stage.mkdir()
            assemble(stage, selected, args)
            stage.rename(dest)


if __name__ == "__main__":
    main()
