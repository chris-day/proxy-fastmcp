"""PRX12 proxy work-package regression cases (mocked unless marked live)."""

import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastmcp import Client, FastMCP

from proxy_fastmcp.config import Config
from proxy_fastmcp import server as proxy_server
from proxy_fastmcp.federation import Federation, encode_mdr_id
from proxy_fastmcp.identity import EcoreIdentity
from proxy_fastmcp.server import build_mcp


def run(awaitable):
    return asyncio.run(awaitable)


def config(tmp_path, *, mapping=None, identity=None):
    return Config("0.0.0.0", 8448, "/mcp", tmp_path / "cert", tmp_path / "key",
                  {"ecore": "https://ecore.example.test/mcp", "mdr": "https://mdr.example.test/mcp"},
                  mapping, identity)


def diagram():
    raw = "@startuml\nactor A\nA -> B : AccountOpeningInstruction\n@enduml\n"
    return {"diagram_id": "mdr:diagram:v2:direct", "diagram_revision": "sha-direct",
            "raw_plantuml": raw, "plantuml_sha256": hashlib.sha256(raw.encode()).hexdigest(),
            "title": "Direct Account Opening", "citation_url": "/diagram/mdr:diagram:v2:direct",
            "source_revision": "mdr-index-1", "publication_release": "2025-2026",
            "original_asset_status": "UNAVAILABLE"}


def native(source, tool, args):
    d = diagram()
    if source == "mdr":
        if tool == "get_diagram":
            return d
        if tool == "get_diagram_provenance":
            return {"diagram_id": d["diagram_id"], "diagram_revision": d["diagram_revision"],
                    "snapshot_id": "snapshot-1", "original_asset_status": "UNAVAILABLE",
                    "publication_release": "2025-2026"}
        if tool == "parse_diagram":
            return {"diagram_id": d["diagram_id"], "diagram_revision": d["diagram_revision"],
                    "participants": [{"id": "AO", "name": "Account Owner"}],
                    "messages": [{"label": "AccountOpeningInstruction"}], "relations": [],
                    "parse_status": "SUPPORTED"}
        if tool == "compare_diagram_narrative":
            return {"diagram_revision": d["diagram_revision"],
                    "findings": [{"kind": "NARRATIVE_ONLY_MENTION", "label": "AccountManagementStatusReport"}],
                    "fidelity_status": "PARTIAL"}
        if tool == "list_mdrs":
            return [{"document_id": "mdr:document:v2:one", "source_revision": "mdr-index-1",
                     "rel_path": "report.md", "doc_title": "Report", "msg_ids": "pacs.008.001.06"}]
        if tool == "get_inventory_summary":
            return {"complete": True, "total_documents": 1, "total_diagrams": 2,
                    "snapshot_id": "snapshot-1", "errors": [], "by_type": {"sequence": 2},
                    "by_domain": {}, "by_syntax_status": {}, "by_original_asset_status": {"UNAVAILABLE": 2}}
    if (source, tool) == ("ecore", "fetch"):
        return {"id": args["id"], "title": "Model", "text": "Model text", "url": "https://example.test/e",
                "metadata": {"source_uri": "file:///old/model.xmi", "source_revision": "ecore-2018"}}
    raise AssertionError((source, tool, args))


def federation(tmp_path, *, mapping=None, identity=None):
    f = Federation(config(tmp_path, mapping=mapping, identity=identity))
    async def call(source, tool, args):
        return native(source, tool, args)
    f.call = call
    return f


def identity_file(tmp_path, physical="file:///old/model.xmi"):
    path = tmp_path / "identity.json"
    path.write_text(json.dumps({"version": "1.0.0", "resources": [
        {"physical_uri": physical, "logical_resource_id": "ecore:resource:v1:repository",
         "source_revision": "ecore-2018"}]}))
    return path


def mapping_file(tmp_path, source_id, target_id, *, status="APPROVED", release="COMPATIBLE",
                 assertion="EXPLICIT_MAPPING", source_revision="sha-direct", target_revision="ecore-2018"):
    path = tmp_path / "mappings.json"
    row = {"mapping_id": "map-1", "source": {"source_id": "mdr", "entity_id": source_id,
           "entity_revision": source_revision}, "target": {"source_id": "ecore", "entity_id": target_id,
           "entity_revision": target_revision}, "predicate": "depicts", "assertion_status": assertion,
           "method": "curated", "release_correspondence": release,
           "evidence_refs": ["reviewed-evidence"], "mapping_revision": "1.0.0",
           "created_by": "fixture", "reviewed_by": "fixture" if status == "APPROVED" else None,
           "lifecycle_status": status}
    path.write_text(json.dumps({"registry_version": "1.0.0", "mappings": [row]}))
    return path


def mapped(tmp_path, **kw):
    idfile = identity_file(tmp_path)
    eid = EcoreIdentity(idfile).public_id("file:///old/model.xmi#_object", "ecore-2018")
    sid = diagram()["diagram_id"] + "#element:participant:0"
    mfile = mapping_file(tmp_path, sid, eid, **kw)
    return federation(tmp_path, mapping=mfile, identity=idfile), sid, eid


def discovered(tmp_path, monkeypatch):
    mdr, ecore = FastMCP("MDR fixture"), FastMCP("Ecore fixture")
    @mdr.tool
    def get_diagram(diagram_id: str, diagram_revision: str | None = None) -> dict:
        return diagram()
    @mdr.tool
    def parse_diagram(diagram_id: str, diagram_revision: str | None = None) -> dict:
        return {"diagram_id": diagram_id}
    @mdr.tool
    def list_diagrams(limit: int = 20, cursor: str | None = None) -> dict:
        return {"snapshot_id": "s", "items": [], "next_cursor": None, "complete": True}
    @mdr.tool
    def get_diagram_provenance(diagram_id: str, diagram_revision: str | None = None) -> dict:
        return {"diagram_id": diagram_id}
    @mdr.tool
    def reindex_mdrs() -> dict:
        return {"changed": 1}
    @ecore.tool
    def fetch(id: str) -> dict:
        return {"id": id}
    monkeypatch.setattr(proxy_server, "create_proxy", lambda url, **kwargs:
                        mdr if "mdr.example" in url else ecore)
    async def collect():
        async with Client(build_mcp(config(tmp_path))) as client:
            return {tool.name: tool for tool in await client.list_tools()}
    return run(collect())


def test_prx12_001_original_tools_advertised(tmp_path):
    names = {t.name for t in run(build_mcp(config(tmp_path)).list_tools())}
    assert {"search", "fetch", "describe_type", "search_elements", "get_neighborhood"} <= names


def test_prx12_002_catalogue_matches_discovery(tmp_path, monkeypatch):
    tools = discovered(tmp_path, monkeypatch)
    assert len(tools) >= 22 and "mdr_get_diagram" in tools
    async def statuses(self):
        return {"ecore": {"status": "available"}, "mdr": {"status": "available"}}
    monkeypatch.setattr(Federation, "source_statuses", statuses)
    async def catalogue():
        async with Client(build_mcp(config(tmp_path))) as client:
            return (await client.call_tool("list_capabilities", {})).structured_content
    rows = {row["public_tool"]: row for row in run(catalogue())["capabilities"]}
    assert set(tools) <= rows.keys()
    assert all(row["availability"] == "unavailable" for name, row in rows.items()
               if name not in tools and row["owner"] in {"mdr", "ecore"})


def test_prx12_003_admin_reindex_not_advertised(tmp_path, monkeypatch):
    names = set(discovered(tmp_path, monkeypatch))
    assert "mdr_reindex_mdrs" not in names
    async def invoke_stale():
        async with Client(build_mcp(config(tmp_path))) as client:
            return await client.call_tool("mdr_reindex_mdrs", {}, raise_on_error=False)
    assert run(invoke_stale()).is_error


def test_prx12_004_native_namespaced_tools(tmp_path, monkeypatch):
    names = set(discovered(tmp_path, monkeypatch))
    assert {"mdr_get_diagram", "mdr_parse_diagram", "mdr_list_diagrams",
            "mdr_get_diagram_provenance"} <= names


def test_prx12_005_native_schema_preserved(tmp_path, monkeypatch):
    tools = discovered(tmp_path, monkeypatch)
    assert "diagram_id" in tools["mdr_get_diagram"].input_schema["properties"]


def test_prx12_006_every_public_route_unique(tmp_path, monkeypatch):
    tools = discovered(tmp_path, monkeypatch)
    assert len(tools) == len(set(tools))
    assert all(t.input_schema for t in tools.values())


def test_prx12_007_inventory_metadata_not_rebuilt(tmp_path, monkeypatch):
    discovered(tmp_path, monkeypatch)
    proxy = build_mcp(config(tmp_path))
    async def exercise():
        async with Client(proxy) as client:
            first = await client.call_tool("mdr_list_diagrams", {"limit": 1})
            return first.structured_content
    response = run(exercise())
    assert response["snapshot_id"] == "s" and response["complete"] is True
    assert response["next_cursor"] is None


def test_prx12_008_raw_diagram_checksum(tmp_path):
    f = federation(tmp_path)
    record = run(f.fetch(diagram()["diagram_id"]))
    assert record["text"] == diagram()["raw_plantuml"]
    assert hashlib.sha256(record["text"].encode()).hexdigest() == record["metadata"]["plantuml_sha256"]


def test_prx12_009_native_diagram_id_and_revision(tmp_path):
    record = run(federation(tmp_path).fetch(diagram()["diagram_id"]))
    assert record["id"] == diagram()["diagram_id"]
    assert record["metadata"]["diagram_revision"] == diagram()["diagram_revision"]


def test_prx12_010_legacy_ecore_and_mdr_route(tmp_path):
    f = federation(tmp_path)
    assert run(f.fetch("legacy-ecore"))["id"] == "legacy-ecore"
    row = {"section_id": 1, "rel_path": "x.md", "source_revision": "s",
           "heading_path": "Overview", "doc_title": "Report", "content": "Evidence",
           "citation_url": "https://example.test/e", "msg_ids": ""}
    async def call(source, tool, args):
        return row if (source, tool) == ("mdr", "read_section") else native(source, tool, args)
    f.call = call
    assert run(f.fetch(encode_mdr_id(row)))["text"] == "Evidence"


def test_prx12_011_stale_mdr_id_rejected(tmp_path):
    f = federation(tmp_path)
    async def call(source, tool, args):
        return {"section_id": 1, "rel_path": "other.md", "source_revision": "s"}
    f.call = call
    with pytest.raises(ValueError):
        run(f.fetch(encode_mdr_id({"section_id": 1, "rel_path": "x.md", "source_revision": "s"})))


def test_prx12_012_original_asset_unavailable(tmp_path):
    record = run(federation(tmp_path).fetch(diagram()["diagram_id"]))
    assert record["metadata"]["original_asset_status"] == "UNAVAILABLE"


def test_prx12_013_findings_separate(tmp_path):
    result = run(federation(tmp_path).reconcile_diagram(diagram()["diagram_id"]))
    assert result["source_local_findings"][0]["kind"] == "NARRATIVE_ONLY_MENTION"
    assert result["cross_source_findings"] == []


def test_prx12_014_absent_08_not_promoted_from_06(tmp_path):
    f = federation(tmp_path)
    async def call(source, tool, args):
        if tool == "search_elements":
            return {"results": [{"id": "graph-06", "score": 40, "source_revision": "ecore-2018"}]}
        if tool == "get_neighborhood":
            return {"nodes": [{"attributes": {k: {"value": v} for k, v in zip(
                ("businessArea", "messageFunctionality", "flavour", "version"),
                ("pacs", "008", "001", "06"))}}]}
        if tool == "fetch":
            return {"id": "evidence-06", "title": "Message", "url": "https://example.test/e",
                    "metadata": {"source_revision": "ecore-2018"}}
        raise AssertionError(tool)
    f.call = call
    result = run(f.resolve_identifier("pacs.008.001.08", ["ecore"]))
    assert not result["candidates"]


def test_prx12_015_positive_06_four_components(tmp_path):
    f = federation(tmp_path)
    async def call(source, tool, args):
        if tool == "search_elements":
            return {"results": [{"id": "graph-06", "score": 40, "source_revision": "ecore-2018"}]}
        if tool == "get_neighborhood":
            return {"nodes": [{"attributes": {k: {"value": v} for k, v in zip(
                ("businessArea", "messageFunctionality", "flavour", "version"),
                ("pacs", "008", "001", "06"))}}]}
        if tool == "fetch":
            return {"id": "evidence-06", "title": "Message", "url": "https://example.test/e",
                    "metadata": {"source_revision": "ecore-2018"}}
        return native(source, tool, args)
    f.call = call
    assert run(f.resolve_identifier("pacs.008.001.06", ["ecore"]))["status"] == "EXACT"


def test_prx12_016_broad_search_distinct_from_exact(tmp_path):
    tools = {t.name: t for t in run(build_mcp(config(tmp_path)).list_tools())}
    assert "keywords" in tools["search_elements"].description
    assert "verified" in tools["resolve_identifier"].description


def test_prx12_017_ambiguous_label_not_identity(tmp_path):
    result = run(federation(tmp_path).diagram_elements(diagram()["diagram_id"]))
    assert all(row["assertion_status"] == "UNRESOLVED" for row in result["elements"])


def test_prx12_018_mapping_provenance_fields(tmp_path):
    f, _, _ = mapped(tmp_path)
    row = f.mappings.records[0]
    assert (row["predicate"], row["evidence_refs"], row["release_correspondence"],
            row["mapping_revision"]) == ("depicts", ["reviewed-evidence"], "COMPATIBLE", "1.0.0")


def test_prx12_019_unapproved_mapping_is_candidate(tmp_path):
    f, sid, eid = mapped(tmp_path, status="PROPOSED", assertion="CANDIDATE")
    result = run(f.trace_path(sid, eid))
    assert result["status"] == "INSUFFICIENT_EVIDENCE"


def test_prx12_020_release_mismatch_not_asserted(tmp_path):
    f, sid, eid = mapped(tmp_path, target_revision="ecore-other-release")
    assert run(f.trace_path(sid, eid))["status"] == "INSUFFICIENT_EVIDENCE"


def test_prx12_021_missing_mapping_has_no_path(tmp_path):
    result = run(federation(tmp_path).trace_path(diagram()["diagram_id"] + "#element:participant:0",
                                                    "ecore:object:v1:missing"))
    assert result["status"] == "INSUFFICIENT_EVIDENCE" and result["paths"] == []


def test_prx12_022_approved_mapping_trace(tmp_path):
    f, sid, eid = mapped(tmp_path)
    result = run(f.trace_path(sid, eid))
    assert result["status"] == "RESOLVED"
    assert result["paths"][0]["steps"][0]["mapping_id"] == "map-1"
    related = run(f.related_evidence(diagram()["diagram_id"]))
    assert related["relationships"][0]["source_entity_id"] == sid
    assert related["relationships"][0]["target_id"] == eid


def test_prx12_023_ecore_typed_directional_trace(tmp_path):
    f = federation(tmp_path)
    async def call(source, tool, args):
        if args["depth"] == 0:
            return {"nodes": [{"id": args["element_id"], "source_revision": "r"}]}
        return {"nodes": [{"id": "A", "source_revision": "r"}, {"id": "B", "source_revision": "r"}],
                "edges": [{"source": "A", "target": "B", "reference": "next",
                           "reference_type": "Type.next", "containment": False}],
                "unresolved": [], "truncated": False}
    f.call = call
    result = run(f.trace_path("A", "B", direction="out"))
    assert result["paths"][0]["steps"][0]["reference"] == "Type.next"


def test_prx12_024_traversal_schema_bounds(tmp_path, monkeypatch):
    tools = discovered(tmp_path, monkeypatch)
    properties = tools["get_trace_path"].input_schema["properties"]
    assert properties["max_depth"]["maximum"] == 5
    assert properties["max_paths"]["maximum"] == 20


def test_prx12_025_trace_limits_reported(tmp_path):
    result = run(federation(tmp_path).trace_path(diagram()["diagram_id"], "ecore:object:v1:x"))
    assert result["complete"] is False and "effective_bounds" in result


def test_prx12_026_logical_id_survives_relocation(tmp_path):
    original = EcoreIdentity(identity_file(tmp_path))
    public = original.public_id("file:///old/model.xmi#_object", "ecore-2018")
    relocated = EcoreIdentity(identity_file(tmp_path, "file:///new/model.xmi"))
    assert relocated.upstream_id(public) == "file:///new/model.xmi#_object"
    f = federation(tmp_path, identity=identity_file(tmp_path))
    second = f.identity.public_id("file:///old/model.xmi#_next", "ecore-2018")
    async def call(source, tool, args):
        if args["depth"] == 0:
            return {"nodes": [{"id": args["element_id"], "source_revision": "ecore-2018"}]}
        return {"nodes": [{"id": "file:///old/model.xmi#_object", "source_revision": "ecore-2018"},
                          {"id": "file:///old/model.xmi#_next", "source_revision": "ecore-2018"}],
                "edges": [{"source": "file:///old/model.xmi#_object", "target": "file:///old/model.xmi#_next",
                           "reference_type": "Type.next", "containment": False}],
                "unresolved": [], "truncated": False}
    f.call = call
    path = run(f.trace_path(public, second, direction="out"))["paths"][0]
    assert path["steps"][0]["source_id"] == public
    assert path["steps"][0]["target_id"] == second


def test_prx12_027_logical_id_hides_physical_path(tmp_path):
    identity = EcoreIdentity(identity_file(tmp_path))
    public = identity.public_id("file:///old/model.xmi#_object", "ecore-2018")
    assert "/old/" not in public and "/new/" not in public


def test_prx12_028_outage_not_empty_success(tmp_path):
    f = federation(tmp_path)
    async def call(source, tool, args):
        if source == "mdr":
            raise RuntimeError("offline")
        return {"results": [{"id": "ecore-id", "title": "Model", "url": "https://example.test/e"}]}
    f.call = call
    result = run(f.search("Account Opening"))
    assert result.partial and result.sources["mdr"]["status"] == "unavailable"
    mapped_federation, sid, eid = mapped(tmp_path)
    mapped_federation.call = call
    trace = run(mapped_federation.trace_path(sid, eid))
    assert trace["status"] == "SOURCE_UNAVAILABLE" and not trace["paths"]


def test_prx12_029_coverage_population_and_mapping_separate(tmp_path, monkeypatch):
    f = federation(tmp_path)
    from proxy_fastmcp import federation as module
    class EcoreClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def read_resource(self, uri):
            return [SimpleNamespace(text=json.dumps({"source_revision": "ecore-2018",
                "coverage": {"objects": 12, "edges": 20, "unresolved": 3}}))]
    monkeypatch.setattr(module, "Client", EcoreClient)
    result = run(f.coverage())
    assert result["sources"]["ecore"]["objects"] == 12
    assert result["sources"]["mdr"]["diagrams"] == 2
    assert result["cross_source_mappings"]["unassessed_diagrams"] == 2


def test_prx12_030_unresolved_ecore_requires_evidence(tmp_path, monkeypatch):
    from proxy_fastmcp import federation as module
    class EcoreClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def read_resource(self, uri):
            return [SimpleNamespace(text=json.dumps({"coverage": {
                "objects": 1, "edges": 0, "unresolved": 4}}))]
    monkeypatch.setattr(module, "Client", EcoreClient)
    result = run(federation(tmp_path).coverage())["sources"]["ecore"]["unresolved_reference_analysis"]
    assert result["count"] == 4 and result["classification"] == "NOT_ASSESSABLE"


def test_prx12_031_original_asset_policy_retained(tmp_path):
    result = run(federation(tmp_path).diagram_provenance(diagram()["diagram_id"]))
    assert result["upstream_provenance"]["original_asset_status"] == "UNAVAILABLE"


def test_prx12_032_connector_inventory_requires_live_refresh(tmp_path):
    names = {t.name for t in run(build_mcp(config(tmp_path)).list_tools())}
    prior = json.loads(Path("tests/fixtures/inventory/proxy_v1_1.json").read_text())
    prior_names = {tool["name"] for tool in prior["tools"]}
    assert "reconcile_diagram" in names and "mdr_reindex_mdrs" not in names
    assert "reconcile_diagram" not in prior_names  # Connector may still hold this older inventory.


def test_prx12_033_direct_evidence_and_parse(tmp_path):
    f = federation(tmp_path)
    record = run(f.fetch(diagram()["diagram_id"]))
    parsed = run(f.diagram_elements(diagram()["diagram_id"]))
    assert "AccountOpeningInstruction" in record["text"]
    assert len(parsed["elements"]) == 2


def test_prx12_034_optional_message_stays_narrative_only(tmp_path):
    f = federation(tmp_path)
    result = run(f.reconcile_diagram(diagram()["diagram_id"]))
    assert result["source_local_findings"][0]["label"] == "AccountManagementStatusReport"
    assert "AccountManagementStatusReport" not in run(f.fetch(diagram()["diagram_id"]))["text"]
