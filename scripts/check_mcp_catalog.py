"""Audit the read-only, registered McpWiz server using Codex CLI and mcp 2.3.0."""

import asyncio
import json
import subprocess

from mcp import Client, StdioServerParameters


async def call(client, name, arguments):
    reply = await client.call_tool(name, arguments)
    if reply.is_error or not isinstance(reply.structured_content, dict):
        raise ValueError(f"{name} did not return a structured result")
    return reply.structured_content


async def audit():
    config = json.loads(subprocess.check_output(["codex", "mcp", "get", "mcpwiz", "--json"]))
    transport = config["transport"]
    if (not config["enabled"] or transport["type"] != "stdio" or transport.get("env")
            or transport.get("cwd") or transport.get("env_vars")
            or any(arg.startswith(("--allow-", "--api-url")) for arg in transport["args"])):
        raise ValueError("This audit expects a default read-only stdio registration")
    server = StdioServerParameters(command=transport["command"], args=transport["args"])
    async with Client(server) as client:
        tools = sorted(t.name for t in (await client.list_tools()).tools)
        status = await call(client, "wiz_status", {})
        if any(status[k] for k in ("allow_write", "allow_desktop", "allow_process_list",
                                    "allowed_api_endpoints")):
            raise ValueError("Expected read-only permissions")
        projects = {}
        mapped = []
        for key, project in sorted(status["projects"].items()):
            guide = await call(client, "wiz_guide", {"project": key})
            if guide != project:
                raise ValueError(f"Inconsistent guide for {key}")
            operations = {op["name"]: op["configured"] for op in guide["operations"]}
            mapped.extend(op["name"] for op in guide["operations"])
            projects[guide["name"]] = {
                "guide_only": guide["guide_only"],
                "backend_available": guide.get("available"),
                "operations": operations,
            }
        if len(projects) != 20 or sorted(mapped) != tools or sorted(status["tools"]) != tools:
            raise ValueError("Project catalog differs from the client tool list")
        return {"permissions": "read-only", "tools": tools, "projects": projects}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(audit()), indent=2, sort_keys=True))
