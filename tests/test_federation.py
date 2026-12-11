import asyncio
from pathlib import Path

import pytest

from proxy_fastmcp.config import Config
from proxy_fastmcp.federation import Federation, decode_mdr_id, encode_mdr_id, mdr_query, section_associations


def config(tmp_path: Path) -> Config:
    return Config("0.0.0.0", 8448, "/mcp", tmp_path / "cert", tmp_path / "key",
                  {"ecore": "https://ecore.example.test/mcp", "mdr": "https://mdr.example.test/mcp"})


def mdr_row() -> dict:
    return {"section_id": 1132, "rel_path": "reports/pain.013.md", "doc_title": "Payment Activation",
            "heading_path": "Overview", "source_revision": "mdr-2026", "citation_url": "https://example.test/mdr/pain.013.md?section=1132"}


def test_mdr_identifier_round_trip_and_validation() -> None:
    row = mdr_row()
    identifier = encode_mdr_id(row)
    assert decode_mdr_id(identifier) == {"section_id": 1132, "rel_path": row["rel_path"], "revision": "mdr-2026"}
    assert encode_mdr_id({**row, "source_revision": "mdr-2027"}) != identifier
    with pytest.raises(ValueError, match="Invalid MDR"):
        decode_mdr_id("mdr:v1:not+base64")
    with pytest.raises(ValueError, match="exact id returned by search"):
        decode_mdr_id("mdr:v1:ig")  # Valid Base64URL, invalid UTF-8 JSON.


def test_plain_text_query_is_safe_for_fts5() -> None:
    assert mdr_query("pacs.008.001.08") == '"pacs.008.001.08"'
    assert mdr_query("Account Opening") == '"Account" OR "Opening"'
    with pytest.raises(ValueError):
        mdr_query("   ")


def test_federated_search_and_fetch_round_trip(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))
    row = mdr_row()

    async def call(source: str, tool: str, arguments: dict):
        if (source, tool) == ("ecore", "search"):
            return {"results": [{"id": "ecore-id", "title": "Ecore payment", "url": "https://example.test/ecore"}]}
        if (source, tool) == ("mdr", "search_mdr"):
            return [row]
        if (source, tool) == ("mdr", "read_section"):
            return {**row, "content": "Authoritative section text", "msg_ids": "pain.013"}
        if (source, tool) == ("ecore", "fetch"):
            return {"id": "ecore-id", "title": "Ecore payment", "text": "Model evidence",
                    "url": "https://example.test/ecore", "metadata": {"source_revision": "ecore-2018"}}
        raise AssertionError((source, tool))

    federation.call = call

    async def exercise():
        result = await federation.search("payment")
        assert [item["source_id"] for item in result.results] == ["ecore", "mdr"]
        assert not result.partial
        assert (await federation.fetch(result.results[0]["id"]))["id"] == "ecore-id"
        fetched = await federation.fetch(result.results[1]["id"])
        assert fetched["url"] == row["citation_url"] and fetched["text"] == "Authoritative section text"
        assert fetched["metadata"]["source_revision"] == "mdr-2026"
        assert fetched["metadata"]["msg_ids_scope"] == "document"
        assert fetched["metadata"]["section_message_ids"] == []

    asyncio.run(exercise())


def test_one_upstream_failure_is_explicitly_partial(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))

    async def call(source: str, tool: str, arguments: dict):
        if source == "mdr":
            raise RuntimeError("offline")
        return {"results": [{"id": "ecore-id", "title": "Ecore payment", "url": "https://example.test/ecore"}]}

    federation.call = call
    result = asyncio.run(federation.search("payment"))
    assert result.partial and result.sources["mdr"]["status"] == "unavailable"
    assert len(result.results) == 1


def test_stale_mdr_identifier_does_not_fetch_wrong_section(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))
    row = mdr_row()

    async def call(source: str, tool: str, arguments: dict):
        return {**row, "source_revision": "mdr-2027", "content": "changed"}

    federation.call = call
    with pytest.raises(ValueError, match="stale"):
        asyncio.run(federation.fetch(encode_mdr_id(row)))


def test_trace_path_preserves_typed_steps_and_terminates_cycle(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))
    edges = [
        {"source": "A", "target": "B", "reference": "next", "reference_type": "Example.next", "index": 0,
         "containment": False},
        {"source": "B", "target": "C", "reference": "next", "reference_type": "Example.next", "index": 0,
         "containment": False},
        {"source": "C", "target": "A", "reference": "back", "reference_type": "Example.back", "index": 0,
         "containment": False},
    ]

    async def call(source: str, tool: str, arguments: dict):
        if arguments["depth"] == 0:
            return {"nodes": [{"id": arguments["element_id"], "source_revision": "ecore-2018"}], "edges": []}
        return {"nodes": [{"id": name, "source_revision": "ecore-2018"} for name in "ABC"],
                "edges": edges, "unresolved": [], "truncated": False}

    federation.call = call
    result = asyncio.run(federation.trace_path("A", "C", direction="out", max_depth=3))
    assert result["status"] == "RESOLVED" and len(result["paths"]) == 1
    assert [step["reference"] for step in result["paths"][0]["steps"]] == ["Example.next", "Example.next"]
    assert [step["direction"] for step in result["paths"][0]["steps"]] == ["outbound", "outbound"]
    assert not result["complete"]  # The upstream graph query has a depth limit.


def test_trace_path_rejects_unmapped_cross_source_relation(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))
    result = asyncio.run(federation.trace_path(encode_mdr_id(mdr_row()), "ecore-id"))
    assert result["status"] == "INSUFFICIENT_EVIDENCE" and not result["paths"]


def test_trace_path_reports_limit_instead_of_unproven_absence(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))

    async def call(source: str, tool: str, arguments: dict):
        if arguments["depth"] == 0:
            return {"nodes": [{"id": arguments["element_id"]}]}
        return {"nodes": [{"id": "A"}], "edges": [], "unresolved": [], "truncated": True}

    federation.call = call
    result = asyncio.run(federation.trace_path("A", "Z", max_depth=1))
    assert result["status"] == "SEARCH_LIMIT_REACHED" and not result["complete"]


def test_classifier_name_resolves_to_verified_ecore_type(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))

    async def fetch(identifier: str):
        return {"found": False, "matches": []}

    async def call(source: str, tool: str, arguments: dict):
        assert (source, tool) == ("ecore", "describe_type")
        return {"id": "urn:example#BusinessTransaction", "name": "BusinessTransaction"}

    federation.fetch = fetch
    federation.call = call
    result = asyncio.run(federation.resolve_identifier("BusinessTransaction"))
    assert result["status"] == "EXACT"
    assert result["candidates"][0]["resolution_method"] == "EXACT_CLASSIFIER_NAME"
    assert result["source_status"]["mdr"] == "not_applicable"


def test_document_ids_are_not_section_associations() -> None:
    associations = section_associations({
        "msg_ids": "pacs.008.001.06,pacs.008.001.08",
        "content": "AccountOpeningInstruction is sent. pacs.008.001.08 is referenced here."})
    assert associations["document_message_ids"] == ["pacs.008.001.06", "pacs.008.001.08"]
    assert associations["section_message_ids"] == ["pacs.008.001.08"]
    assert associations["referenced_messages"] == [{
        "name": "AccountOpeningInstruction", "scope": "section_text",
        "method": "literal_text_mention", "version_status": "UNRESOLVED"}]
    assert associations["resolved_message_ids"] == []


def test_full_message_id_search_requires_all_four_components(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))
    rows = [{"id": "graph-06", "score": 40, "source_revision": "ecore-2018"},
            {"id": "graph-08", "score": 40, "source_revision": "ecore-2018"}]

    async def call(source: str, tool: str, arguments: dict):
        if (source, tool) == ("ecore", "search_elements"):
            return {"results": rows}
        if (source, tool) == ("ecore", "get_neighborhood"):
            version = arguments["element_id"][-2:]
            values = dict(zip(("businessArea", "messageFunctionality", "flavour", "version"),
                              ("pacs", "008", "001", version), strict=True))
            return {"nodes": [{"attributes": {key: {"value": value} for key, value in values.items()}}]}
        if (source, tool) == ("ecore", "fetch"):
            return {"id": "evidence-" + arguments["id"][-2:], "title": "Message ID", "url": "https://example.test/evidence"}
        if (source, tool) == ("mdr", "search_mdr"):
            return [mdr_row()]
        if (source, tool) == ("mdr", "read_section"):
            return {**mdr_row(), "content": "A different message is described", "msg_ids": "pacs.008.001.08"}
        raise AssertionError((source, tool))

    federation.call = call
    search = asyncio.run(federation.search("pacs.008.001.08"))
    assert [item["id"] for item in search.results] == ["evidence-08"]
    result = asyncio.run(federation.resolve_identifier("pacs.008.001.08"))
    assert result["status"] == "EXACT"
    assert [item["evidence_id"] for item in result["candidates"]] == ["evidence-08"]
    assert result["related_versions"][0]["identifier"] == "pacs.008.001.06"


def test_message_id_document_tag_alone_is_not_a_section_match(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))

    async def call(source: str, tool: str, arguments: dict):
        if (source, tool) == ("mdr", "search_mdr"):
            return [mdr_row()]
        assert (source, tool) == ("mdr", "read_section")
        return {**mdr_row(), "content": "AccountOpeningInstruction is sent.",
                "msg_ids": "pacs.008.001.08"}

    federation.call = call
    result = asyncio.run(federation.resolve_identifier("pacs.008.001.08", sources=["mdr"]))
    assert result["status"] == "NOT_FOUND"
    assert result["candidates"] == []


def test_literal_mdr_section_identifier_is_retrievable(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))

    async def call(source: str, tool: str, arguments: dict):
        if tool == "search_mdr":
            return [mdr_row()]
        assert tool == "read_section"
        return {**mdr_row(), "content": "The pacs.008.001.08 message is documented here.",
                "msg_ids": "pacs.008.001.06,pacs.008.001.08"}

    federation.call = call
    result = asyncio.run(federation.search("pacs.008.001.08", sources=["mdr"]))
    assert [item["id"] for item in result.results] == [encode_mdr_id(mdr_row())]
    assert result.results[0]["match_status"] == "EXACT_SECTION_MENTION"
    resolution = asyncio.run(federation.resolve_identifier("pacs.008.001.08", sources=["mdr"]))
    assert resolution["status"] == "NORMALISED"
    assert resolution["candidates"][0]["relationship_assertion"] == "DOCUMENTS_IDENTIFIER"


def test_exact_identifier_candidate_window_reports_incompleteness(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))

    async def call(source: str, tool: str, arguments: dict):
        if tool == "search_elements":
            return {"results": [{"id": f"candidate-{index}", "score": 40}
                                for index in range(100)]}
        assert tool == "get_neighborhood"
        return {"nodes": [{"attributes": {}}]}

    federation.call = call
    result = asyncio.run(federation.search("pacs.008.001.08", sources=["ecore"]))
    assert result.results == [] and result.partial
    assert result.sources["ecore"]["status"] == "incomplete"


def test_changed_mdr_candidate_is_reported_as_unavailable(tmp_path: Path) -> None:
    federation = Federation(config(tmp_path))

    async def call(source: str, tool: str, arguments: dict):
        if tool == "search_mdr":
            return [mdr_row()]
        return "Section not found"

    federation.call = call
    with pytest.raises(RuntimeError, match="All selected upstreams are unavailable"):
        asyncio.run(federation.search("pacs.008.001.08", sources=["mdr"]))
