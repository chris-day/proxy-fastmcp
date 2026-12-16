"""Check the deployed proxy against both configured upstreams."""

import argparse
import asyncio
import base64
import hashlib

from fastmcp import Client


async def check(url: str, expect_plantuml: bool = False) -> None:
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
        if expect_plantuml:
            if not {"plantuml_validate", "plantuml_render"} <= names:
                raise RuntimeError("Missing PlantUML utility tools")
            source = "@startuml\nAlice -> Bob : smoke\n@enduml"
            validated = await client.call_tool("plantuml_validate", {"source": source})
            if validated.is_error or not validated.structured_content.get("valid"):
                raise RuntimeError("PlantUML validation failed")
            rendered = await client.call_tool("plantuml_render", {"source": source, "format": "both"})
            if rendered.is_error or [block.mime_type for block in rendered.content] != ["image/png", "image/svg+xml"]:
                raise RuntimeError("PlantUML image forwarding failed")
            records = rendered.structured_content["images"]
            if len(records) != 2:
                raise RuntimeError("PlantUML manifest incomplete")
            for block, record in zip(rendered.content, records):
                data = base64.b64decode(block.data, validate=True)
                if block.mime_type != record["mime_type"] or len(data) != record["byte_count"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
                    raise RuntimeError("PlantUML image digest mismatch")
    print("MDR and Ecore tools and Ecore resource are available over HTTPS")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url", nargs="?", default="https://starlord.perdl.com:8448/mcp")
    parser.add_argument("--expect-plantuml", action="store_true")
    args = parser.parse_args()
    asyncio.run(check(args.url, args.expect_plantuml))


if __name__ == "__main__":
    main()
