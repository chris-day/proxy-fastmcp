"""Check the deployed proxy against both configured upstreams."""

import argparse
import asyncio

from fastmcp import Client


async def check(url: str) -> None:
    async with Client(url) as client:
        names = {tool.name for tool in await client.list_tools()}
        expected = {"mdr_list_mdrs", "ecore_search"}
        missing = expected - names
        if missing:
            raise RuntimeError(f"Missing proxy tools: {', '.join(sorted(missing))}")
        await client.call_tool("mdr_list_mdrs", {})
        await client.call_tool("ecore_search", {"query": "Payment"})
        resources = {str(resource.uri) for resource in await client.list_resources()}
        if "ecore://ecore/schema" not in resources:
            raise RuntimeError("Missing namespaced Ecore schema resource")
        await client.read_resource("ecore://ecore/schema")
    print("MDR and Ecore tools and Ecore resource are available over HTTPS")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url", nargs="?", default="https://starlord.perdl.com:8448/mcp")
    args = parser.parse_args()
    asyncio.run(check(args.url))


if __name__ == "__main__":
    main()
