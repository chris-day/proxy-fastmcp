"""Capture an MCP server's negotiated inventory and selected calls."""

import argparse
import asyncio
import json
from pathlib import Path

from fastmcp import Client

from proxy_fastmcp.config import load_config
from proxy_fastmcp.server import build_mcp


async def inspect(target, calls: list[tuple[str, dict]]) -> dict:
    async with Client(target) as client:
        tools = await client.list_tools()  # FastMCP follows every tools/list cursor.
        resources = await client.list_resources()
        output = {
            "protocol_version": client.protocol_version,
            "server_info": client.server_info.model_dump(mode="json") if client.server_info else None,
            "server_capabilities": client.server_capabilities.model_dump(mode="json") if client.server_capabilities else None,
            "tools": [tool.model_dump(mode="json", exclude_none=True) for tool in tools],
            "resources": [resource.model_dump(mode="json", exclude_none=True) for resource in resources],
            "calls": {},
        }
        for name, arguments in calls:
            try:
                result = await client.call_tool(name, arguments)
                output["calls"][name] = {
                    "is_error": result.is_error,
                    "structured_content": result.structured_content,
                    "data": result.data,
                }
            except Exception as exc:
                output["calls"][name] = {"error_type": type(exc).__name__, "error": str(exc)}
        return output


def main() -> None:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--url")
    target.add_argument("--proxy-config")
    parser.add_argument("--call", nargs=2, action="append", metavar=("NAME", "JSON_ARGUMENTS"), default=[])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    calls = [(name, json.loads(arguments)) for name, arguments in args.call]
    source = build_mcp(load_config(args.proxy_config)) if args.proxy_config else args.url
    result = asyncio.run(inspect(source, calls))
    encoded = json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded)
    else:
        print(encoded)


if __name__ == "__main__":
    main()
