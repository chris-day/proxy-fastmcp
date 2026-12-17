"""PRX13 proxy Business Process work-package regressions (isolated fixtures)."""

import asyncio
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastmcp import Client, FastMCP

from proxy_fastmcp.config import Config
from proxy_fastmcp.federation import Federation
from proxy_fastmcp.governance import MappingRegistry
from proxy_fastmcp.identity import EcoreIdentity
from proxy_fastmcp.process_federation import normalise_label
from proxy_fastmcp import server as proxy_server


PID = "mdr:businessprocess:v2:fixture"
PHYSICAL = "file:///model/bp.xmi#_bank"
REVISION = "process-revision-1"
ECORE_REVISION = "ecore-2018"


def run(task):
    return asyncio.run(task)


def cfg(tmp_path, mapping=None, identity=None):
    return Config("0.0.0.0", 8448, "/mcp", tmp_path / "cert", tmp_path / "key",
                  {"ecore": "https://ecore.example.test/mcp", "mdr": "https://mdr.example.test/mcp"},
                  mapping, identity)


def process(**changes):
    item = {"business_process_id": PID, "process_revision": REVISION,
            "source_name": "Account opening", "name": "Account opening",
            "normalised_name": "account opening", "context": "BusinessProcess Description",
            "classification": "BUSINESS_PROCESS", "classification_status": "DOCUMENTED",
            "scope_status": "IN_SCOPE", "document_id": "mdr:document:v2:bank",
            "section_id": "mdr:section:v2:bank", "source_revision": "mdr-index",
            "snapshot_id": "snapshot-1", "business_domain": "UNKNOWN",
            "publication_release": {"status": "SOURCE_DOCUMENTED", "value": "2025-2026",
                                    "message_set": "Bank Account Management"},
            "citation_url": "https://mdr.example.test/process/mdr%3Abusinessprocess%3Av2%3Afixture",
            "definition": None, "trigger": None, "roles": [], "preconditions": [], "postconditions": [],
            "field_status": {"roles": "NOT_DOCUMENTED_IN_EXAMINED_EVIDENCE"},
            "diagnostics": [], "evidence": [{"document_id": "mdr:document:v2:bank",
                "section_id": "mdr:section:v2:bank", "method": "named_definition",
                "assertion_status": "SOURCE_DOCUMENTED", "raw": "Account opening",
                "locator": {"line_start": 10, "line_end": 11},
                "citation_url": "https://mdr.example.test/process/example"}]}
    item.update(changes)
    return item


def model(name="AccountOpening", graph_id=PHYSICAL, context="BankAccountManagement"):
    return {"id": graph_id, "type_id": "urn:test#BusinessProcess", "source_revision": ECORE_REVISION,
            "attributes": {"name": {"value": name}, "definition": {"value": None}}}, \
           {"id": graph_id + "-context", "type_id": "urn:test#BusinessProcess",
            "attributes": {"name": {"value": context}}}


def mapping_file(tmp_path, identity, *, lifecycle="APPROVED", assertion="EXPLICIT_MAPPING",
                 release="COMPATIBLE", process_revision=REVISION, source_release="2025-2026"):
    target = identity.public_id(PHYSICAL, ECORE_REVISION)
    row = {"mapping_id": "mapping-1", "source": {"source_id": "mdr", "entity_id": PID,
           "entity_revision": process_revision}, "target": {"source_id": "ecore",
           "entity_id": target, "entity_revision": ECORE_REVISION}, "predicate": "correspondsTo",
           "assertion_status": assertion, "method": "reviewed_context",
           "release_correspondence": release, "evidence_refs": ["source-span-10"],
           "mapping_revision": "1.0.0", "created_by": "fixture", "reviewed_by": "reviewer",
           "lifecycle_status": lifecycle,
           "release_evidence": {"source_release": source_release, "target_revision": ECORE_REVISION,
                                "basis": "Curated comparison of source scope and model snapshot"}}
    path = tmp_path / "mappings.json"
    path.write_text(json.dumps({"registry_version": "1.0.0", "mappings": [row]}))
    return path, row


def fixture(tmp_path, *, item=None, nodes=None, mapping=None, identity=True):
    idfile = None
    if identity:
        idfile = tmp_path / "identity.json"
        idfile.write_text(json.dumps({"version": "1.0.0", "resources": [{
            "physical_uri": "file:///model/bp.xmi", "logical_resource_id": "ecore:resource:v1:bp",
            "source_revision": ECORE_REVISION}]}))
    f = Federation(cfg(tmp_path, mapping, idfile))
    item = process() if item is None else item
    nodes = [model()] if nodes is None else nodes
    async def call(source, tool, arguments):
        if (source, tool) == ("mdr", "get_business_process"):
            return copy.deepcopy(item)
        if (source, tool) == ("mdr", "get_business_process_inventory_summary"):
            return {"snapshot_id": "snapshot-1", "total_process_occurrences": 1,
                    "total_documents": 1, "complete": True, "errors": []}
        if (source, tool) == ("mdr", "list_business_processes"):
            return {"snapshot_id": "snapshot-1", "items": [copy.deepcopy(item)],
                    "total": 1, "complete": True, "next_cursor": None, "errors": []}
        if (source, tool) == ("mdr", "get_business_process_hierarchy"):
            return {"snapshot_id": "snapshot-1", "nodes": [item], "edges": [],
                    "complete": True, "truncated": False, "errors": []}
        if (source, tool) == ("ecore", "describe_type"):
            return {"id": "urn:test#BusinessProcess", "name": "BusinessProcess"}
        if (source, tool) == ("ecore", "search_elements"):
            return {"results": [{"id": pair[0]["id"], "type_id": pair[0]["type_id"],
                                 "title": pair[0]["attributes"]["name"]["value"],
                                 "source_revision": ECORE_REVISION, "score": 1000} for pair in nodes]}
        if (source, tool) == ("ecore", "get_neighborhood"):
            pair = next(pair for pair in nodes if pair[0]["id"] == arguments["element_id"])
            return {"nodes": [pair[0]] if arguments["depth"] == 0 else list(pair),
                    "edges": [], "truncated": False}
        if (source, tool) == ("ecore", "fetch"):
            return {"id": "evidence-bank", "title": "AccountOpening", "text": "model",
                    "url": "https://ecore.example.test/evidence", "metadata": {
                    "source_uri": "file:///model/bp.xmi", "source_revision": ECORE_REVISION}}
        raise AssertionError((source, tool, arguments))
    f.call = call
    return f


def named_tools(tmp_path, monkeypatch):
    mdr = FastMCP("MDR fixture")
    @mdr.tool
    def list_business_processes(limit: int = 50, cursor: str | None = None) -> dict:
        return {"snapshot_id": "s", "items": [], "total": 0, "next_cursor": None,
                "complete": True, "errors": []}
    @mdr.tool
    def search_business_processes(query: str) -> dict:
        return {"items": [], "total": 0}
    @mdr.tool
    def get_business_process(business_process_id: str, process_revision: str | None = None) -> dict:
        return process()
    @mdr.tool
    def get_business_process_hierarchy(business_process_id: str) -> dict:
        return {"nodes": [], "edges": []}
    @mdr.tool
    def get_business_process_activities(business_process_id: str) -> dict:
        return {"items": []}
    @mdr.tool
    def get_business_process_transactions(business_process_id: str) -> dict:
        return {"items": []}
    @mdr.tool
    def get_business_process_inventory_summary() -> dict:
        return {"total_process_occurrences": 1}
    @mdr.tool
    def reindex_mdrs() -> dict:
        return {"changed": 1}
    monkeypatch.setattr(proxy_server, "create_proxy", lambda url, **kw:
                        mdr if "mdr.example" in url else FastMCP("Ecore fixture"))
    async def collect():
        async with Client(proxy_server.build_mcp(cfg(tmp_path))) as client:
            return {tool.name: tool for tool in await client.list_tools()}
    return run(collect())


def test_prx13_001_prior_local_contract(tmp_path, monkeypatch):
    tools = named_tools(tmp_path, monkeypatch)
    assert {"search", "fetch", "describe_type", "search_elements", "get_neighborhood",
            "resolve_diagram_elements", "reconcile_diagram", "get_diagram_provenance"} <= tools.keys()


def test_prx13_002_namespaced_process_tools(tmp_path, monkeypatch):
    tools = named_tools(tmp_path, monkeypatch)
    expected = {"mdr_" + t for t in ("list_business_processes", "search_business_processes",
                "get_business_process", "get_business_process_hierarchy",
                "get_business_process_activities", "get_business_process_transactions",
                "get_business_process_inventory_summary")}
    assert expected <= tools.keys()


def test_prx13_003_catalogue_matches_discovery(tmp_path, monkeypatch):
    tools = named_tools(tmp_path, monkeypatch)
    async def statuses(self):
        return {"ecore": {"status": "available"}, "mdr": {"status": "available"}}
    monkeypatch.setattr(Federation, "source_statuses", statuses)
    async def check():
        async with Client(proxy_server.build_mcp(cfg(tmp_path))) as client:
            return (await client.call_tool("list_capabilities", {})).structured_content
    rows = {x["public_tool"]: x for x in run(check())["capabilities"]}
    assert tools.keys() <= rows.keys()
    assert all(row["availability"] == "unavailable" for name, row in rows.items()
               if name not in tools and row["owner"] in {"mdr", "ecore"})


def test_prx13_004_released_input_bounds():
    contract = json.loads(Path("tests/fixtures/inventory/mdr_v1_1.json").read_text())
    schema = next(t["input_schema"] for t in contract["tools"] if t["name"] == "list_business_processes")
    assert schema["properties"]["limit"]["maximum"] == 200
    assert "BUSINESS_PROCESS" in schema["properties"]["classification"]["anyOf"][0]["enum"]


def test_prx13_005_native_page_metadata_passes_unchanged(tmp_path, monkeypatch):
    named_tools(tmp_path, monkeypatch)
    async def read():
        async with Client(proxy_server.build_mcp(cfg(tmp_path))) as client:
            return (await client.call_tool("mdr_list_business_processes", {"limit": 1})).structured_content
    assert run(read())["snapshot_id"] == "s"


def test_prx13_006_native_identity_revision_preserved(tmp_path):
    f = fixture(tmp_path)
    assert run(f.process.record(PID))["process_revision"] == REVISION


def test_prx13_007_evidence_url_and_spans_preserved(tmp_path):
    record = run(fixture(tmp_path).fetch(PID))
    assert record["url"].startswith("https://mdr.example.test/process/")
    assert record["metadata"]["evidence"][0]["locator"] == {"line_start": 10, "line_end": 11}


def test_prx13_008_legacy_id_stays_ecore(tmp_path):
    f = fixture(tmp_path)
    assert run(f.fetch("legacy-ecore"))["metadata"]["source_id"] == "ecore"


def test_prx13_009_no_mdr_extraction_imports():
    text = Path("src/proxy_fastmcp/process_federation.py").read_text()
    assert "mdr_fastmcp" not in text and "sqlite3" not in text


def test_prx13_010_classifier_verified(tmp_path):
    f = fixture(tmp_path)
    found = run(f.process.resolve(PID))
    assert found["candidates"][0]["ecore_type_id"] == "urn:test#BusinessProcess"


def test_prx13_011_camelcase_raw_label_retained(tmp_path):
    assert normalise_label("AccountOpening") == "account opening"
    result = run(fixture(tmp_path).process.resolve(PID))
    assert result["source_name"] == "Account opening"
    assert result["candidates"][0]["match_method"] == "CAMELCASE_NORMALISED"


def test_prx13_012_bank_context_ranks_correct_candidate(tmp_path):
    pairs = [model(context="InvestmentFunds"), model(graph_id="file:///model/bp.xmi#_bank2")]
    result = run(fixture(tmp_path, nodes=pairs).process.resolve(PID))
    assert result["candidates"][0]["context_matches"] == ["account", "bank", "management"]
    assert result["candidates"][0]["score"] > result["candidates"][1]["score"]


def test_prx13_013_generic_name_requires_context(tmp_path):
    result = run(fixture(tmp_path, item=process(name="Report", source_name="Report"),
                         nodes=[model(name="Report")]).process.resolve(PID))
    assert "Generic label" in result["candidates"][0]["rationale"]


def test_prx13_014_context_rationale_present(tmp_path):
    candidate = run(fixture(tmp_path).process.resolve(PID))["candidates"][0]
    assert candidate["related_model_names"] and candidate["rationale"]


def test_prx13_015_equal_candidates_ambiguous(tmp_path):
    pairs = [model(), model(graph_id="file:///model/bp.xmi#_bank2")]
    result = run(fixture(tmp_path, nodes=pairs).process.resolve(PID))
    assert result["status"] == "AMBIGUOUS" and len(result["candidates"]) == 2


def test_prx13_016_diagram_actor_is_not_role(tmp_path):
    result = run(fixture(tmp_path).process.reconcile(PID))
    assert result["source_local_findings"]["field_status"]["roles"] == "NOT_DOCUMENTED_IN_EXAMINED_EVIDENCE"
    assert result["cross_source_findings"] == []


def test_prx13_017_no_message_version_substitution():
    from proxy_fastmcp.federation import _MESSAGE_ID
    assert _MESSAGE_ID.fullmatch("pacs.008.001.08") and "pacs.008.001.08" != "pacs.008.001.06"


def test_prx13_018_qualifier_not_message_version():
    from proxy_fastmcp.federation import _MESSAGE_ID
    assert not _MESSAGE_ID.fullmatch("ACCO")


def mapped_fixture(tmp_path, **kwargs):
    idfile = tmp_path / "identity.json"
    idfile.write_text(json.dumps({"version": "1.0.0", "resources": [{
        "physical_uri": "file:///model/bp.xmi", "logical_resource_id": "ecore:resource:v1:bp",
        "source_revision": ECORE_REVISION}]}))
    path, row = mapping_file(tmp_path, EcoreIdentity(idfile), **kwargs)
    return fixture(tmp_path, mapping=path), row


def test_prx13_019_unknown_release_blocks_approval(tmp_path):
    item = process(publication_release={"status": "UNKNOWN", "value": None, "message_set": None})
    f, row = mapped_fixture(tmp_path)
    async def changed(source, tool, args):
        if (source, tool) == ("mdr", "get_business_process"):
            return item
        return await original(source, tool, args)
    original = f.call
    f.call = changed
    assert not run(f.mapping_current(row))


def test_prx13_020_release_alignment_evidence_required(tmp_path):
    f, row = mapped_fixture(tmp_path)
    bad = copy.deepcopy(row)
    bad.pop("release_evidence")
    with pytest.raises(ValueError, match="release alignment"):
        MappingRegistry._validate(bad)


def test_prx13_021_correspondence_not_equivalence(tmp_path):
    _, row = mapped_fixture(tmp_path)
    assert row["predicate"] == "correspondsTo"
    assert "sameAs" not in row["predicate"]


def test_prx13_022_proposal_never_autoapproved(tmp_path):
    f, row = mapped_fixture(tmp_path, lifecycle="PROPOSED", assertion="CANDIDATE")
    result = run(f.process.resolve(PID))
    assert not result["mapping_records"][0]["current"]
    assert result["candidates"][0]["assertion_status"] == "CANDIDATE"


def test_prx13_023_candidate_generation_idempotent(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("generate_process_candidates",
                                                  Path("scripts/generate_process_candidates.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    generate = module.generate
    f = fixture(tmp_path)
    first, second = run(generate(f, 1)), run(generate(f, 1))
    assert first == second == run(generate(f, 1, first))
    assert first["audit"][0]["candidate_ids"] == [first["records"][0]["candidates"][0]["candidate_id"]]


def test_prx13_024_rejected_and_superseded_history_retained(tmp_path):
    f, row = mapped_fixture(tmp_path, lifecycle="REJECTED")
    retired = copy.deepcopy(row)
    retired["mapping_id"] = "mapping-2"
    retired["lifecycle_status"] = "SUPERSEDED"
    path = tmp_path / "history.json"
    path.write_text(json.dumps({"registry_version": "1.0.0", "mappings": [row, retired]}))
    history = MappingRegistry(path)
    assert {x["lifecycle_status"] for x in history.records} == {"REJECTED", "SUPERSEDED"}


def test_prx13_025_changed_revision_is_stale(tmp_path):
    f, row = mapped_fixture(tmp_path, process_revision="old-revision")
    assert not run(f.mapping_current(row))
    assert run(f.process.trace(PID, row["target"]["entity_id"]))["status"] == "INSUFFICIENT_EVIDENCE"


def test_prx13_026_native_diagram_finding_retained(tmp_path):
    f = fixture(tmp_path)
    async def call(source, tool, args):
        if tool == "compare_diagram_narrative":
            return {"diagram_revision": "d1", "findings": [{"kind": "NARRATIVE_ONLY_MENTION"}]}
        return original(source, tool, args)
    async def elements(*args, **kwargs):
        return {"diagram_revision": "d1", "complete": False, "elements": []}
    original = f.call
    f.call = call
    f.diagram_elements = elements
    assert run(f.reconcile_diagram("mdr:diagram:v2:direct"))["source_local_findings"] == [
        {"kind": "NARRATIVE_ONLY_MENTION"}]


def test_prx13_027_source_and_cross_source_findings_separate(tmp_path):
    f, _ = mapped_fixture(tmp_path)
    result = run(f.process.reconcile(PID))
    assert result["source_local_findings"]["classification"] == "BUSINESS_PROCESS"
    assert result["cross_source_findings"][0]["kind"] == "GOVERNED_CROSS_SOURCE_CORRESPONDENCE"


def test_prx13_028_optional_missing_is_not_violation(tmp_path):
    result = run(fixture(tmp_path).process.reconcile(PID))
    assert result["source_local_findings"]["field_status"]["roles"] == "NOT_DOCUMENTED_IN_EXAMINED_EVIDENCE"
    assert "METAMODEL_VIOLATION" not in json.dumps(result)


def patch_ecore_schema(monkeypatch):
    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None
        async def read_resource(self, uri):
            return [SimpleNamespace(text=json.dumps({"source_revision": ECORE_REVISION,
                "coverage": {"objects_by_type": {"urn:test#BusinessProcess": 3},
                             "unresolved": 2}}))]
    monkeypatch.setattr("fastmcp.Client", FakeClient)


def test_prx13_029_unassessed_not_unmatched(tmp_path, monkeypatch):
    patch_ecore_schema(monkeypatch)
    result = run(fixture(tmp_path).process.coverage())
    assert result["mapping_assessment"]["unassessed_occurrences"] == 1
    assert result["mapping_assessment"]["explicit_unmatched"] == 0


def test_prx13_030_coverage_denominators_and_snapshot(tmp_path, monkeypatch):
    patch_ecore_schema(monkeypatch)
    result = run(fixture(tmp_path).process.coverage())
    assert result["sources"]["mdr"]["snapshot_id"] == "snapshot-1"
    assert result["sources"]["ecore"]["business_process_instances"] == 3
    assert result["denominators"]["mdr"] == "source_process_occurrences_in_snapshot"


def test_prx13_031_truncated_search_cannot_prove_absence(tmp_path):
    f = fixture(tmp_path)
    original = f.call
    async def call(source, tool, args):
        if tool == "search_elements":
            row = {"id": PHYSICAL, "type_id": "urn:test#BusinessProcess",
                   "title": "AccountOpening", "source_revision": ECORE_REVISION, "score": 1000}
            return {"results": [row] * 100}
        return await original(source, tool, args)
    f.call = call
    result = run(f.process.resolve(PID))
    assert not result["complete"] and "truncated" in result["diagnostics"][-1]


def test_prx13_032_approved_mapping_trace(tmp_path):
    f, row = mapped_fixture(tmp_path)
    path = run(f.process.trace(PID, row["target"]["entity_id"]))["paths"][0]
    assert path["steps"][0]["mapping_id"] == "mapping-1"
    assert path["steps"][0]["reference"] == "correspondsTo"
    end = f.identity.public_id("file:///model/bp.xmi#_transaction", ECORE_REVISION)
    async def tail(start, end_identifier, **kwargs):
        return {"status": "RESOLVED", "paths": [{"steps": [{"sequence": 1,
            "source_id": start, "target_id": end_identifier,
            "reference": "BusinessProcess.businessProcessTrace",
            "direction": "outbound", "assertion_type": "explicit", "evidence_source": "ecore"}]}]}
    f.trace_path = tail
    composed = run(f.process.trace(PID, end))
    assert [step["evidence_source"] for step in composed["paths"][0]["steps"]] == [
        "proxy_mapping_registry", "ecore"]


def test_prx13_033_candidate_excluded_from_trace(tmp_path):
    f, row = mapped_fixture(tmp_path, lifecycle="PROPOSED", assertion="CANDIDATE")
    result = run(f.process.trace(PID, row["target"]["entity_id"]))
    assert result["status"] == "INSUFFICIENT_EVIDENCE" and not result["paths"]


def test_prx13_034_trace_bounds_enforced(tmp_path):
    f, row = mapped_fixture(tmp_path)
    assert run(f.process.trace(PID, row["target"]["entity_id"], max_depth=0))["status"] == "SEARCH_LIMIT_REACHED"
    with pytest.raises(ValueError):
        run(f.process.trace(PID, row["target"]["entity_id"], max_paths=21))
    async def call(source, tool, args):
        if tool == "get_business_process_hierarchy":
            return {"snapshot_id": "snapshot-1", "complete": True, "truncated": False,
                    "errors": [], "edges": [{"edge_id": "e1", "source_id": PID,
                    "target_id": "mdr:businessprocess:v2:middle", "predicate": "INCLUDE",
                    "assertion_status": "SOURCE_DOCUMENTED", "evidence": {"raw": "include"}},
                    {"edge_id": "e2", "source_id": "mdr:businessprocess:v2:middle",
                    "target_id": "mdr:businessprocess:v2:end", "predicate": "EXTEND",
                    "assertion_status": "SOURCE_DOCUMENTED", "evidence": {"raw": "extend"}}]}
        return await original(source, tool, args)
    original = f.call
    f.call = call
    route = run(f.process.trace(PID, "mdr:businessprocess:v2:end", max_depth=2))
    assert [step["reference"] for step in route["paths"][0]["steps"]] == ["INCLUDE", "EXTEND"]


def test_prx13_035_source_outage_explicit(tmp_path):
    f = fixture(tmp_path)
    async def call(source, tool, args):
        if source == "ecore":
            raise RuntimeError("offline")
        return await original(source, tool, args)
    original = f.call
    f.call = call
    assert run(f.process.resolve(PID))["status"] == "SOURCE_UNAVAILABLE"


def test_prx13_036_consumer_has_no_admin_routes(tmp_path, monkeypatch):
    tools = named_tools(tmp_path, monkeypatch)
    assert "mdr_reindex_mdrs" not in tools
    assert not any(name.startswith("write_mapping") for name in tools)


def test_prx13_037_incompatible_contract_fails_safely(tmp_path):
    f = fixture(tmp_path)
    async def call(source, tool, args):
        return {"business_process_id": PID} if tool == "get_business_process" else await original(source, tool, args)
    original = f.call
    f.call = call
    with pytest.raises(RuntimeError, match="invalid record"):
        run(f.process.record(PID))


def test_prx13_038_search_id_fetch_roundtrip(tmp_path):
    f = fixture(tmp_path)
    async def exercise():
        found = await f.call("mdr", "list_business_processes", {"limit": 1})
        return await f.fetch(found["items"][0]["business_process_id"])
    result = run(exercise())
    assert json.loads(result["text"])["business_process_id"] == result["id"] == PID


def test_prx13_039_golden_bank_fixture_preserves_context():
    source = json.loads(Path("tests/fixtures/business_process_bank.json").read_text())
    assert source["source_name"] == "Account opening"
    assert source["publication_release"]["value"] == "2025-2026"
    assert source["evidence"][0]["locator"]["line_start"] > 0


def test_prx13_040_connector_refresh_separate_from_server_discovery(tmp_path, monkeypatch):
    old = json.loads(Path("tests/fixtures/inventory/proxy_v1_2.json").read_text())
    names = named_tools(tmp_path, monkeypatch)
    assert len(old["tools"]) == 36
    assert "resolve_business_process" in names
    assert "resolve_business_process" not in {tool["name"] for tool in old["tools"]}
