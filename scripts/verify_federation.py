"""Verify legacy routes and source-aware search/fetch with live upstreams."""

import argparse
import asyncio

from fastmcp import Client

from proxy_fastmcp.config import load_config
from proxy_fastmcp.server import build_mcp


async def verify(config_path: str | None, url: str | None) -> None:
    target = url if url is not None else build_mcp(load_config(config_path or "config.toml"))
    async with Client(target) as client:
        tools = {tool.name for tool in await client.list_tools()}
        required = {"search", "fetch", "describe_type", "search_elements", "get_neighborhood",
                    "mdr_search_mdr", "ecore_search", "list_sources", "health_check"}
        assert required <= tools, sorted(required - tools)
        for name, arguments in (
            ("describe_type", {"type_id": "BusinessTransaction"}),
            ("search_elements", {"query": "Payment", "limit": 2}),
            ("get_neighborhood", {"element_id": "not-a-real-id", "depth": 0}),
        ):
            result = await client.call_tool(name, arguments)
            assert not result.is_error, name
        search = (await client.call_tool("search", {"query": "payment"})).structured_content
        assert search and not search["partial"], search
        ecore_item = next(item for item in search["results"] if not item["id"].startswith("mdr:"))
        mdr_item = next(item for item in search["results"] if item["id"].startswith("mdr:"))
        for item in (ecore_item, mdr_item):
            record = (await client.call_tool("fetch", {"id": item["id"]})).structured_content
            assert record and record["id"] == item["id"] and record["url"] == item["url"]
        health = (await client.call_tool("health_check", {})).structured_content
        assert health and health["status"] == "healthy", health
    print(f"Verified {len(tools)} public tools, legacy calls, both search sources, both fetch routes, and health")


def main() -> None:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--config", default="config.toml")
    target.add_argument("--url")
    args = parser.parse_args()
    asyncio.run(verify(args.config, args.url))


if __name__ == "__main__":
    main()
