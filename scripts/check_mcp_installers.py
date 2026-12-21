"""Replay the installer matrix through an isolated read-only McpWiz server (mcp 2.3.0)."""

import argparse
import asyncio
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

from mcp import Client, StdioServerParameters

MATRIX = Path(__file__).resolve().parents[1] / "research/results/installer-matrix.tsv"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


async def call(client, tool, arguments):
    reply = await client.call_tool(tool, arguments)
    if reply.is_error or not isinstance(reply.structured_content, dict):
        raise ValueError(f"{tool} failed: {reply.content}")
    (text,) = reply.content
    if json.loads(text.text) != reply.structured_content:
        raise ValueError(f"{tool} returned inconsistent JSON")
    return reply.structured_content


async def worker(args, root, queue, results):
    server = StdioServerParameters(
        command=str(args.mwz.resolve(strict=True)),
        args=["--root", str(root), "--exewiz", str(args.ewiz.resolve(strict=True)),
              "--timeout-seconds", "300"],
        cwd=str(root),
    )
    async with Client(server, read_timeout_seconds=320) as client:
        status = await call(client, "wiz_status", {})
        if any(status[key] for key in ("allow_write", "allow_desktop", "allow_process_list",
                                       "allowed_api_endpoints")):
            raise ValueError("Unexpected permissions")
        operations = status["projects"]["exewiz"]["operations"]
        enabled = {op["name"] for op in operations if op["configured"]}
        if not {"exewiz_inspect", "exewiz_test"} <= enabled:
            raise ValueError("The server needs both ExeWiz operations")
        while queue:
            index, row = queue.pop()
            project, tag = row["repository"], row["release"]
            if args.collection is not None:
                guide = await call(client, "wiz_guide", {"project": project, "include_installers": True})
                entry, = [item for item in guide["installers"]["packages"] if item["release"] == tag]
                filename = f"{project}-{tag}-Setup.ewz"
                source = args.collection / filename
                if (entry["file"] != filename or entry["sha256"] != row["sha256"]
                        or entry["targets"] != sorted(row["extracted_targets"].split(","))
                        or entry["bytes"] != int(row["bytes"]) or source.stat().st_size != entry["bytes"]):
                    raise ValueError(f"Different installer guide or file size for {project} {tag}")
            else:
                directory = (args.current if row["package_kind"] == "current-native"
                             else args.history / project / tag)
                source = directory / row["file"]
            package = root / "input.ewz"
            shutil.copyfile(source, package)
            if digest(package) != row["sha256"]:
                raise ValueError(f"Different package for {project} {tag}")
            payload = {"path": package.name}
            info = await call(client, "exewiz_inspect", payload)
            check = await call(client, "exewiz_test", payload)
            report = check["report"]
            targets = [r["target"] for r in report["results"]]
            if (check["ok"] is not True or check["executed"] is not False
                    or "update" in info or info != report["info"]
                    or targets != info["targets"] or targets != row["extracted_targets"].split(",")
                    or digest(package) != row["sha256"] or list(root.iterdir()) != [package]):
                raise ValueError(f"Unexpected result or workspace change for {project} {tag}")
            results[index] = [
                (project, tag, row["sha256"], item["target"], item["files"], item["bytes"], "false")
                for item in report["results"]
            ]
            package.unlink()
            print(f"Verified {project} {tag}", file=sys.stderr, flush=True)


async def replay(args, base):
    with MATRIX.open(encoding="utf-8") as records:
        queue = list(enumerate(csv.DictReader(records, delimiter="\t")))
    queue.reverse()
    results = [None] * len(queue)
    async with asyncio.TaskGroup() as group:
        for index in range(args.jobs):
            root = base / str(index)
            root.mkdir()
            group.create_task(worker(args, root, queue, results))
    table = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    table.writerow(("repository", "release", "sha256", "target", "files", "bytes", "executed"))
    for rows in results:
        table.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mwz", type=Path)
    parser.add_argument("ewiz", type=Path)
    parser.add_argument("current", nargs="?", type=Path)
    parser.add_argument("history", nargs="?", type=Path)
    parser.add_argument("--collection", type=Path, help="Look up versioned files through wiz_guide")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    if (args.collection is None and (args.current is None or args.history is None)
            or args.collection is not None and (args.current is not None or args.history is not None)):
        parser.error("Provide either CURRENT HISTORY or --collection DIR")
    with tempfile.TemporaryDirectory() as workspace:
        asyncio.run(replay(args, Path(workspace)))
