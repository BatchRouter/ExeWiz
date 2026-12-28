"""Fetch the 18 report archives for one successful ExeWiz native workflow."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from collect_source_reports import TARGETS

API = "repos/BatchRouter/ExeWiz/actions"
MODES = {"independent": "independent", "platform-tests": "headless", "desktop": "desktop"}
MAX_BYTES = 4 * 1024 * 1024


def gh(endpoint):
    return subprocess.check_output(["gh", "api", f"{API}/{endpoint}"], timeout=90)


def unpack(data, digest, folder, expected):
    if len(data) > MAX_BYTES or "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Incorrect artifact size or digest for {folder.name}")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = archive.infolist()
        if (len(files) != len(expected) or set(archive.namelist()) != expected
                or sum(item.file_size for item in files) > MAX_BYTES):
            raise ValueError(f"Wrong set or size of reports for {folder.name}")
        folder.mkdir(parents=True)
        for name in sorted(expected):
            raw = archive.read(name)
            json.loads(raw)
            (folder / name).write_bytes(raw)


def fetch(run, revision, root):
    meta = json.loads(gh(f"runs/{run}"))
    if (meta["head_sha"] != revision or meta["conclusion"] != "success"
            or meta["path"] != ".github/workflows/native-source.yml"):
        raise ValueError("Check the run, workflow, revision and conclusion")
    response = json.loads(gh(f"runs/{run}/artifacts?per_page=100"))
    files = {a["name"]: a for a in response["artifacts"]}
    if response["total_count"] != len(files) or len(files) != len(TARGETS) * len(MODES):
        raise ValueError("Missing or duplicate workflow artifacts")
    hashes = {}
    for runner, (system, arch) in TARGETS.items():
        host = system.lower().replace("darwin", "macos") + "-" + arch.replace("amd64", "x64")
        languages = {"c", "cpp", "csharp", "go", "js", "python", "rust"}
        if host not in {"windows-arm64", "macos-x64"}:
            languages.add("java")
        for prefix, mode in MODES.items():
            name = f"{prefix}-{runner}"
            artifact = files[name]
            if (artifact["expired"] or artifact["workflow_run"]["id"] != run
                    or artifact["workflow_run"]["head_sha"] != revision
                    or not 0 < artifact["size_in_bytes"] <= MAX_BYTES):
                raise ValueError(f"Expired or unexpected artifact {name}")
            independent = mode == "independent"
            folder = root / name if independent else root / mode / host
            expected = {"independent.json"} if independent else {f"{lang}.json" for lang in languages}
            data = gh(f"artifacts/{artifact['id']}/zip")
            unpack(data, artifact["digest"], folder, expected)
            hashes[name] = artifact["digest"]
    manifest = {"revision": revision, "run": run, "archive_digests": hashes}
    (root / "artifacts.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New directory for both collectors")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run", required=True, type=int)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.commit) or args.run < 1 or args.directory.exists():
        parser.error("Provide a full commit, a positive run ID and a new destination")
    with tempfile.TemporaryDirectory(dir=args.directory.parent) as temp:
        dest = Path(temp) / "reports"
        fetch(args.run, args.commit, dest)
        dest.rename(args.directory)
