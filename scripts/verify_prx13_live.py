"""Read-only live MDR v1.1 to proxy Business Process contract verification."""

import argparse
import asyncio
import json
from pathlib import Path

from fastmcp import Client

from proxy_fastmcp.config import load_config
from proxy_fastmcp.server import build_mcp


def unpack(result):
    if result.is_error:
        raise AssertionError(str(result.content))
    value = result.structured_content
    return value["result"] if isinstance(value, dict) and set(value) == {"result"} else value


async def verify(config, contract):
    native = {tool["name"]: tool for tool in contract["tools"]}
    async with Client(config.upstreams["mdr"]) as upstream, Client(build_mcp(config)) as proxy:
        upstream_tools = {tool.name: tool for tool in await upstream.list_tools()}
        proxy_tools = {tool.name: tool for tool in await proxy.list_tools()}
        baseline = json.loads(Path("tests/fixtures/inventory/proxy_v1_2.json").read_text())
        old_names = {tool["name"] for tool in baseline["tools"]}
        assert old_names <= proxy_tools.keys()
        assert len(proxy_tools) == 47
        assert "mdr_reindex_mdrs" not in proxy_tools
        for name, schema in native.items():
            source = upstream_tools[name]
            exposed = proxy_tools["mdr_" + name]
            assert source.description == exposed.description == schema["description"], name
            assert source.input_schema == exposed.input_schema == schema["input_schema"], name
            if schema.get("output_schema"):
                assert source.output_schema == exposed.output_schema == schema["output_schema"], name
        catalogue = unpack(await proxy.call_tool("list_capabilities", {}))
        assert {row["public_tool"] for row in catalogue["capabilities"]} == proxy_tools.keys()
        first = unpack(await proxy.call_tool("mdr_list_business_processes", {"limit": 2}))
        second = unpack(await proxy.call_tool("mdr_list_business_processes", {
            "limit": 2, "cursor": first["next_cursor"], "snapshot_id": first["snapshot_id"]}))
        assert first["snapshot_id"] == second["snapshot_id"]
        assert len({item["business_process_id"] for item in first["items"] + second["items"]}) == 4
        assert first["total"] >= 4 and first["complete"] and not first["errors"]
        upstream_search = unpack(await upstream.call_tool("search_business_processes", {
            "query": "Account opening", "limit": 10}))
        public_search = unpack(await proxy.call_tool("mdr_search_business_processes", {
            "query": "Account opening", "limit": 10}))
        assert upstream_search == public_search
        item = next(row for row in public_search["items"] if row["source_name"] == "Account opening")
        identifier = item["business_process_id"]
        native_record = unpack(await upstream.call_tool("get_business_process", {
            "business_process_id": identifier}))
        forwarded = unpack(await proxy.call_tool("mdr_get_business_process", {
            "business_process_id": identifier}))
        fetched = unpack(await proxy.call_tool("fetch", {"id": identifier}))
        assert forwarded == native_record
        assert json.loads(fetched["text"]) == native_record
        assert fetched["id"] == identifier and fetched["url"] == native_record["citation_url"]
        assert fetched["metadata"]["evidence"] == native_record["evidence"]
        resolution = unpack(await proxy.call_tool("resolve_business_process", {
            "business_process_id": identifier, "max_candidates": 8}))
        assert resolution["candidates"] and resolution["status"] in {"CANDIDATES", "AMBIGUOUS"}
        assert all(candidate["assertion_status"] == "CANDIDATE" for candidate in resolution["candidates"])
        reconciliation = unpack(await proxy.call_tool("reconcile_business_process", {
            "business_process_id": identifier}))
        assert reconciliation["source_local_findings"]["classification"] == "BUSINESS_PROCESS"
        assert not reconciliation["cross_source_findings"]
        coverage = unpack(await proxy.call_tool("get_business_process_coverage", {}))
        assert coverage["sources"]["mdr"]["total_process_occurrences"] == first["total"]
        assert coverage["sources"]["mdr"]["snapshot_id"] == first["snapshot_id"]
        assert coverage["mapping_assessment"]["unassessed_occurrences"] == first["total"]
        trace = unpack(await proxy.call_tool("get_business_process_trace", {
            "start_identifier": identifier, "end_identifier": "ecore:object:v1:unknown"}))
        assert trace["status"] == "INSUFFICIENT_EVIDENCE" and not trace["paths"]
        return {"status": "PASS", "proxy_tool_count": len(proxy_tools),
                "native_schema_matches": len(native), "snapshot_id": first["snapshot_id"],
                "process_occurrences": first["total"], "sample_process_id": identifier,
                "candidate_count": len(resolution["candidates"]),
                "candidate_names": [candidate["ecore_name"] for candidate in resolution["candidates"]],
                "trace_status": trace["status"], "coverage_status": coverage["status"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--contract", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = asyncio.run(verify(load_config(args.config), json.loads(Path(args.contract).read_text())))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
