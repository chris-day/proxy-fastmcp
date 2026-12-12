"""Read-only live verification of the released MDR contract through an in-memory proxy."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from fastmcp import Client

from proxy_fastmcp.config import load_config
from proxy_fastmcp.server import build_mcp


DIAGRAMS = {
    "Direct": "mdr:diagram:v2:096a5b0d8a4f437cb5eee1f8da51ce69",
    "Intermediary": "mdr:diagram:v2:a4383fb78e774151b341d139290053f0",
}


def data(result):
    if result.is_error:
        raise AssertionError(str(result.content))
    value = result.structured_content
    return value["result"] if isinstance(value, dict) and set(value) == {"result"} else value


async def verify(config, contract):
    proxy = build_mcp(config)
    async with Client(proxy) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
        expected = {"search", "fetch", "describe_type", "search_elements", "get_neighborhood",
                    "resolve_diagram_elements", "reconcile_diagram", "get_diagram_provenance"}
        assert expected <= tools.keys()
        assert "mdr_reindex_mdrs" not in tools
        native = contract["tools"]
        for tool in native:
            public = tools["mdr_" + tool["name"]]
            assert public.description == tool["description"], tool["name"]
            assert public.input_schema == tool["input_schema"], tool["name"]
            if tool.get("output_schema"):
                assert public.output_schema == tool["output_schema"], tool["name"]
        inventory = data(await client.call_tool("mdr_list_diagrams", {"limit": 2}))
        assert inventory["snapshot_id"] and inventory["total"] >= 2
        assert len(inventory["items"]) == 2 and inventory["next_cursor"]
        next_page = data(await client.call_tool("mdr_list_diagrams", {
            "limit": 2, "cursor": inventory["next_cursor"]}))
        assert next_page["snapshot_id"] == inventory["snapshot_id"]
        assert set(item["diagram_id"] for item in inventory["items"]).isdisjoint(
            item["diagram_id"] for item in next_page["items"])
        outcomes = {}
        for name, identifier in DIAGRAMS.items():
            upstream = data(await client.call_tool("mdr_get_diagram", {"diagram_id": identifier}))
            fetched = data(await client.call_tool("fetch", {"id": identifier}))
            parsed = data(await client.call_tool("mdr_parse_diagram", {"diagram_id": identifier}))
            compared = data(await client.call_tool("mdr_compare_diagram_narrative", {"diagram_id": identifier}))
            composed = data(await client.call_tool("reconcile_diagram", {"diagram_id": identifier}))
            provenance = data(await client.call_tool("get_diagram_provenance", {"diagram_id": identifier}))
            assert fetched["id"] == upstream["diagram_id"] == identifier
            assert fetched["text"] == upstream["raw_plantuml"]
            assert hashlib.sha256(fetched["text"].encode()).hexdigest() == upstream["plantuml_sha256"]
            assert fetched["metadata"]["diagram_revision"] == upstream["diagram_revision"]
            assert composed["source_local_findings"] == compared["findings"]
            assert provenance["upstream_provenance"]["diagram_revision"] == upstream["diagram_revision"]
            assert upstream["original_asset_status"] == "UNAVAILABLE"
            assert composed["cross_source_findings"] == []
            outcomes[name] = {"diagram_id": identifier, "diagram_revision": upstream["diagram_revision"],
                              "participants": len(parsed["participants"]),
                              "messages": len(parsed["messages"]),
                              "findings": [finding.get("kind") for finding in compared["findings"]],
                              "original_asset_status": upstream["original_asset_status"]}
        assert outcomes["Direct"]["participants"] == 2 and outcomes["Direct"]["messages"] == 2
        assert outcomes["Intermediary"]["participants"] == 3 and outcomes["Intermediary"]["messages"] == 4
        assert "NARRATIVE_ONLY_MENTION" in outcomes["Direct"]["findings"]
        coverage = data(await client.call_tool("get_coverage", {}))
        assert coverage["sources"]["mdr"]["diagrams"] >= 2
        health = data(await client.call_tool("health_check", {}))
        assert health["sources"]["ecore"]["status"] == "available"
        assert health["sources"]["mdr"]["status"] == "available"
        return {"tool_count": len(tools), "native_schema_matches": len(native),
                "inventory_snapshot": inventory["snapshot_id"], "examples": outcomes,
                "coverage": {"ecore_objects": coverage["sources"]["ecore"]["objects"],
                             "mdr_documents": coverage["sources"]["mdr"]["documents"],
                             "mdr_diagrams": coverage["sources"]["mdr"]["diagrams"]},
                "health": health["status"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--contract", required=True)
    args = parser.parse_args()
    result = asyncio.run(verify(load_config(args.config), json.loads(Path(args.contract).read_text())))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
