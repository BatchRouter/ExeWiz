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
            directory = (args.current if row["package_kind"] == "current-native"
                         else args.history / project / tag)
            package = root / "input.ewz"
            shutil.copyfile(directory / row["file"], package)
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
    for name in ("mwz", "ewiz", "current", "history"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    with tempfile.TemporaryDirectory() as workspace:
        asyncio.run(replay(parser.parse_args(), Path(workspace)))
