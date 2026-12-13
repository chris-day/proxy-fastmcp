"""Evidence-preserving coordination of the Ecore and MDR MCP servers."""

import asyncio
import base64
import binascii
import json
import re
import hashlib
from collections import deque
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

from fastmcp import Client

from .config import Config
from .governance import MappingRegistry
from .identity import EcoreIdentity
from .process_federation import PROCESS_PREFIX, ProcessFederation


SOURCES = ("ecore", "mdr")
AUTHORITY = {
    "ecore": ("ISO 20022 Ecore Repository", "metamodel_and_repository_instances"),
    "mdr": ("ISO 20022 Message Definition Reports", "documentary_evidence"),
}
SEARCH_SCHEMA = {
    "type": "object",
    "required": ["results"],
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "title", "url"],
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "url": {"type": "string", "format": "uri"},
                },
            },
        },
    },
}
FETCH_SCHEMA = {
    "type": "object", "required": ["id", "title", "text", "url"],
    "properties": {"id": {"type": "string"}, "title": {"type": "string"},
                   "text": {"type": "string"},
                   "url": {"type": ["string", "null"], "format": "uri"},
                   "metadata": {"type": "object"}, "found": {"type": "boolean"}},
}
_ID_PATTERN = re.compile(r"^mdr:v1:([A-Za-z0-9_-]+)$")
_MESSAGE_ID = re.compile(r"^[A-Za-z]{4}\.[0-9]{3}\.[0-9]{3}\.[0-9]{2}$")
MDR_V2_PREFIXES = ("mdr:document:v2:", "mdr:section:v2:", "mdr:diagram:v2:", PROCESS_PREFIX)


def mdr_evidence_id(row: dict[str, Any]) -> str:
    """Use MDR's persistent section ID when the released contract supplies it."""
    identifier = row.get("persistent_section_id")
    return identifier if isinstance(identifier, str) and identifier.startswith("mdr:section:v2:") else encode_mdr_id(row)


def encode_mdr_id(row: dict[str, Any]) -> str:
    """Qualify a section with its source revision and document identity."""
    payload = {
        "revision": row["source_revision"],
        "rel_path": row["rel_path"],
        "section_id": row["section_id"],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "mdr:v1:" + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_mdr_id(identifier: str) -> dict[str, Any]:
    match = _ID_PATTERN.fullmatch(identifier)
    if not match or len(match[1]) > 4096:
        raise ValueError("Invalid MDR evidence identifier; use the exact id returned by search")
    try:
        encoded = match[1]
        payload = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise ValueError("Invalid MDR evidence identifier; use the exact id returned by search") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"revision", "rel_path", "section_id"}
        or not isinstance(payload["revision"], str)
        or not payload["revision"]
        or not isinstance(payload["rel_path"], str)
        or not payload["rel_path"]
        or isinstance(payload["section_id"], bool)
        or not isinstance(payload["section_id"], int)
        or payload["section_id"] <= 0
    ):
        raise ValueError("Invalid MDR evidence identifier; use the exact id returned by search")
    return payload


def mdr_query(query: str) -> str:
    """Treat public queries as text, never as caller-supplied FTS5 syntax."""
    query = query.strip()
    if not query:
        raise ValueError("query must not be blank")
    if _MESSAGE_ID.fullmatch(query):
        return f'"{query}"'
    words = re.findall(r"\w+", query, flags=re.UNICODE)[:8]
    if not words:
        raise ValueError("query must contain searchable text")
    return " OR ".join(f'"{word}"' for word in words)


@dataclass
class SearchOutcome:
    results: list[dict[str, Any]]
    sources: dict[str, dict[str, Any]]

    @property
    def partial(self) -> bool:
        return any(value["status"] != "available" for value in self.sources.values())


class Federation:
    def __init__(self, config: Config, timeout: float = 15.0) -> None:
        self.config = config
        self.timeout = timeout
        self._calls = asyncio.Semaphore(16)
        self.mappings = MappingRegistry(config.mapping_registry_file)
        self.identity = EcoreIdentity(config.ecore_resource_map_file)
        self.process = ProcessFederation(self)

    def mdr_url(self, citation: str) -> str:
        origin = urlsplit(self.config.upstreams["mdr"])
        base = f"{origin.scheme}://{origin.netloc}/"
        return urljoin(base, citation)

    async def call(self, source: str, tool: str, arguments: dict[str, Any]) -> Any:
        if source not in SOURCES:
            raise ValueError(f"Unknown source: {source}")
        try:
            async with self._calls:
                async with asyncio.timeout(self.timeout):
                    async with Client(self.config.upstreams[source], timeout=self.timeout, init_timeout=self.timeout) as client:
                        result = await client.call_tool(tool, arguments)
        except TimeoutError as exc:
            raise RuntimeError(f"{source} upstream timed out") from exc
        except (ConnectionError, OSError) as exc:
            raise RuntimeError(f"{source} upstream unavailable: {type(exc).__name__}") from exc
        if result.is_error:
            raise RuntimeError(f"{source} upstream returned a tool error for {tool}")
        content = result.structured_content
        if isinstance(content, dict) and set(content) == {"result"}:
            return content["result"]
        return content if content is not None else result.data

    async def discover(self, source: str) -> dict[str, Any]:
        try:
            async with asyncio.timeout(self.timeout):
                async with Client(self.config.upstreams[source], timeout=self.timeout, init_timeout=self.timeout) as client:
                    tools = await client.list_tools()
                    return {
                        "status": "available", "tool_names": [tool.name for tool in tools],
                        "protocol_version": client.protocol_version,
                        "server_name": client.server_info.name if client.server_info else None,
                    }
        except Exception as exc:
            return {"status": "unavailable", "error_type": type(exc).__name__, "tool_names": []}

    async def source_statuses(self) -> dict[str, dict[str, Any]]:
        outcomes = await asyncio.gather(*(self.discover(name) for name in SOURCES))
        return dict(zip(SOURCES, outcomes, strict=True))

    async def exact_ecore_message(self, identifier: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
        """Verify all four identifier components against typed Ecore objects."""
        parts = identifier.lower().split(".")
        response = await self.call("ecore", "search_elements", {
            "query": identifier, "type_id": "MessageDefinitionIdentifier", "limit": 100})
        rows = response["results"]
        # The inspected Ecore implementation scores each of the four exact
        # components at 10. Lower-scored rows cannot match all four fields.
        candidates = [row for row in rows if row["score"] >= 40]

        async def verify(row: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
            graph = await self.call("ecore", "get_neighborhood", {
                "element_id": row["id"], "direction": "both", "depth": 0, "limit": 1})
            nodes = graph.get("nodes", [])
            if not nodes:
                raise RuntimeError("Ecore identifier candidate could not be traversed")
            attributes = nodes[0].get("attributes", {})
            actual = [str(attributes.get(name, {}).get("value", "")).lower()
                      for name in ("businessArea", "messageFunctionality", "flavour", "version")]
            if actual[:3] != parts[:3]:
                return None, None
            evidence = await self.call("ecore", "fetch", {"id": row["id"]})
            if evidence.get("found", True) is False:
                raise RuntimeError("Ecore identifier candidate could not be fetched")
            item = {"id": evidence["id"], "title": evidence["title"], "url": evidence["url"],
                    "source_id": "ecore", "source_record_id": evidence["id"],
                    "source_revision": row.get("source_revision")}
            if actual == parts:
                return {**item, "match_status": "EXACT"}, None
            return None, {**item, "identifier": ".".join(actual), "match_status": "RELATED_VERSION"}

        checked = await asyncio.gather(*(verify(row) for row in candidates))
        # A full 100-row window with no lower-scored row cannot prove that
        # every equal-scored candidate was seen.
        incomplete = len(rows) == 100 and all(row["score"] >= 40 for row in rows)
        return ([exact for exact, _ in checked if exact is not None],
                [related for _, related in checked if related is not None], incomplete)

    async def exact_mdr_sections(self, identifier: str, limit: int) -> tuple[list[dict[str, Any]], bool]:
        """Decline section-exact claims absent a native section-local ID contract."""
        rows = await self.call("mdr", "search_mdr", {
            "query": mdr_query(identifier), "msg_id": identifier.lower(), "limit": min(limit, 100)})
        items = []
        for row in rows:
            local_ids = row.get("section_message_ids")
            if isinstance(local_ids, list) and identifier.lower() in local_ids:
                items.append({"id": mdr_evidence_id(row),
                              "title": row["heading_path"] or row["doc_title"] or row["rel_path"],
                              "url": row["citation_url"], "source_id": "mdr",
                              "source_record_id": row.get("persistent_section_id") or str(row["section_id"]),
                              "source_revision": row["source_revision"], "rel_path": row["rel_path"],
                              "match_status": "EXACT_SECTION_MENTION"})
        return items, any(not isinstance(row.get("section_message_ids"), list) for row in rows)

    async def search(self, query: str, sources: list[str] | None = None, limit: int = 20) -> SearchOutcome:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValueError("limit must be 1..100")
        selected = SOURCES if sources is None else tuple(dict.fromkeys(sources))
        if not selected or any(name not in SOURCES for name in selected):
            raise ValueError("sources must contain ecore, mdr, or both")
        if not query.strip() or len(query) > 512:
            raise ValueError("query must contain 1..512 characters of searchable text")
        query = query.strip()

        async def one(source: str) -> tuple[list[dict[str, Any]], bool]:
            if _MESSAGE_ID.fullmatch(query):
                if source == "ecore":
                    items, _, incomplete = await self.exact_ecore_message(query)
                else:
                    items, incomplete = await self.exact_mdr_sections(query, limit)
                return items, incomplete
            if source == "ecore":
                response = await self.call("ecore", "search", {"query": query})
                return ([{**item, "source_id": "ecore", "source_record_id": item["id"]}
                         for item in response["results"]], False)
            response = await self.call("mdr", "search_mdr", {"query": mdr_query(query), "limit": limit})
            return ([{"id": mdr_evidence_id(row), "title": row["heading_path"] or row["doc_title"] or row["rel_path"],
                      "url": row["citation_url"], "source_id": "mdr",
                      "source_record_id": row.get("persistent_section_id") or str(row["section_id"]),
                      "source_revision": row["source_revision"], "rel_path": row["rel_path"]}
                     for row in response], False)

        responses = await asyncio.gather(*(one(source) for source in selected), return_exceptions=True)
        statuses: dict[str, dict[str, Any]] = {}
        batches: dict[str, list[dict[str, Any]]] = {}
        for source, response in zip(selected, responses, strict=True):
            if isinstance(response, BaseException):
                statuses[source] = {"status": "unavailable", "error_type": type(response).__name__}
                batches[source] = []
            else:
                items, incomplete = response
                statuses[source] = {"status": "incomplete" if incomplete else "available"}
                batches[source] = items
        if all(value["status"] == "unavailable" for value in statuses.values()):
            raise RuntimeError("All selected upstreams are unavailable")
        # Round-robin keeps both sources visible even when Ecore fills its 20-result window.
        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        for index in range(max((len(batch) for batch in batches.values()), default=0)):
            for source in selected:
                batch = batches[source]
                if index < len(batch) and batch[index]["id"] not in seen:
                    results.append(batch[index])
                    seen.add(batch[index]["id"])
                    if len(results) >= limit:
                        return SearchOutcome(results, statuses)
        return SearchOutcome(results, statuses)

    async def fetch(self, identifier: str) -> dict[str, Any]:
        if not identifier or len(identifier) > 4096:
            raise ValueError("id must contain 1..4096 characters")
        if identifier.startswith(PROCESS_PREFIX):
            return await self.process.fetch(identifier)
        if identifier.startswith("mdr:diagram:v2:"):
            diagram = await self.call("mdr", "get_diagram", {"diagram_id": identifier})
            if not isinstance(diagram, dict) or diagram.get("diagram_id") != identifier:
                raise RuntimeError("MDR diagram response did not match the requested ID")
            raw = diagram["raw_plantuml"]
            if not isinstance(raw, str) or len(raw.encode()) > 1_000_000:
                raise RuntimeError("MDR diagram exceeds the proxy response limit")
            if hashlib.sha256(raw.encode()).hexdigest() != diagram.get("plantuml_sha256"):
                raise RuntimeError("MDR diagram checksum does not match source content")
            provenance = await self.call("mdr", "get_diagram_provenance", {"diagram_id": identifier,
                                                                             "diagram_revision": diagram["diagram_revision"]})
            if provenance.get("diagram_revision") != diagram["diagram_revision"]:
                raise RuntimeError("MDR diagram revision changed during retrieval")
            return {"id": identifier, "title": diagram["title"], "text": raw,
                    "url": self.mdr_url(diagram["citation_url"]),
                    "metadata": {"source_id": "mdr", "evidence_type": "diagram",
                                 "authority": "derived_documentary_evidence",
                                 "diagram_revision": diagram["diagram_revision"],
                                 "snapshot_id": provenance["snapshot_id"],
                                 "source_revision": diagram["source_revision"],
                                 "publication_release": diagram.get("publication_release"),
                                 "plantuml_sha256": diagram["plantuml_sha256"],
                                 "original_asset_status": diagram["original_asset_status"],
                                 "provenance": provenance}}
        if identifier.startswith("mdr:section:v2:"):
            resolved = await self.call("mdr", "resolve_section", {"section_id": identifier})
            if not isinstance(resolved, dict) or resolved.get("section_id") != identifier:
                raise RuntimeError("MDR persistent section response did not match the requested ID")
            section = await self.call("mdr", "read_section", {
                "section_id": resolved["observed_section_row_id"]})
            if (not isinstance(section, dict)
                    or section.get("persistent_section_id") != identifier
                    or section.get("snapshot_id") != resolved.get("snapshot_id")):
                raise ValueError("MDR section changed during retrieval; retry from search")
            record = self._section_record(identifier, section)
            record["url"] = self.mdr_url(record["url"])
            return record
        if identifier.startswith("mdr:document:v2:"):
            rows = await self.call("mdr", "list_mdrs", {})
            matches = [row for row in rows if row.get("document_id") == identifier]
            if len(matches) != 1:
                raise ValueError("MDR document ID is not available in the current snapshot")
            row = matches[0]
            content = await self.call("mdr", "read_mdr", {"rel_path": row["rel_path"]})
            if not isinstance(content, str) or len(content.encode()) > 1_000_000:
                raise RuntimeError("MDR document exceeds the proxy response limit")
            url = self.mdr_url("/mdr/" + quote(row["rel_path"], safe="/"))
            return {"id": identifier, "title": row["doc_title"], "text": content, "url": url,
                    "metadata": {"source_id": "mdr", "evidence_type": "document",
                                 "authority": "authoritative_documentary_evidence",
                                 "source_revision": row["source_revision"], "msg_ids": row["msg_ids"],
                                 "msg_ids_scope": row.get("msg_ids_scope", "DOCUMENT")}}
        if identifier.startswith("mdr:"):
            payload = decode_mdr_id(identifier)
            section = await self.call("mdr", "read_section", {"section_id": payload["section_id"]})
            if (
                not isinstance(section, dict)
                or section.get("source_revision") != payload["revision"]
                or section.get("rel_path") != payload["rel_path"]
                or section.get("section_id") != payload["section_id"]
            ):
                raise ValueError("MDR evidence identifier is stale or no longer matches its source section")
            if "persistent_section_id" in section:
                raise ValueError("Legacy MDR v1 ID cannot be verified against the migrated index; search for a persistent section ID")
            return self._section_record(identifier, section)
        logical = self.identity.is_logical(identifier)
        upstream_identifier = self.identity.upstream_id(identifier) if logical else identifier
        response = await self.call("ecore", "fetch", {"id": upstream_identifier})
        if not isinstance(response, dict):
            raise RuntimeError("Ecore fetch returned an invalid response")
        if logical and response.get("found", True):
            metadata = response.get("metadata", {})
            revision = metadata.get("source_revision")
            source_uri = metadata.get("source_uri")
            mapped = self.identity.by_physical.get((source_uri, revision))
            if mapped is None:
                raise RuntimeError("Ecore response has no configured logical resource identity")
            replacements = {physical: public for (physical, _), public in self.identity.by_physical.items()}
            def logicalize(value: Any) -> Any:
                if isinstance(value, str):
                    for physical, public in replacements.items():
                        value = value.replace(physical, public)
                    return value
                if isinstance(value, list):
                    return [logicalize(item) for item in value]
                if isinstance(value, dict):
                    return {key: logicalize(item) for key, item in value.items()}
                return value
            response = logicalize(response)
            response = {**response, "id": identifier,
                        "metadata": {**response["metadata"], "source_uri": mapped,
                                     "source_record_id": identifier}}
        metadata = response.get("metadata")
        if isinstance(metadata, dict):
            response = {**response, "metadata": {**metadata, "source_id": "ecore", "authority": "authoritative"}}
        return response

    @staticmethod
    def _section_record(identifier: str, section: dict[str, Any]) -> dict[str, Any]:
        """Preserve source text and explicit upstream scope without reparsing it."""
        return {"id": identifier,
                "title": section["heading_path"] or section["doc_title"] or section["rel_path"],
                "text": section["content"], "url": section["citation_url"],
                "metadata": {"source_id": "mdr", "evidence_type": "section",
                             "source_record_id": section.get("persistent_section_id") or str(section["section_id"]),
                             "source_revision": section["source_revision"],
                             "snapshot_id": section.get("snapshot_id"),
                             "rel_path": section["rel_path"], "msg_ids": section["msg_ids"],
                             "msg_ids_scope": section.get("msg_ids_scope", "DOCUMENT"),
                             "section_message_ids": section.get("section_message_ids"),
                             "referenced_messages": section.get("referenced_messages"),
                             "section_association_status": "SOURCE_SUPPLIED" if "section_message_ids" in section
                             else "NOT_ASSESSED_BY_UPSTREAM", "authority": "authoritative"}}

    async def resolve_identifier(self, identifier: str, sources: list[str] | None = None) -> dict[str, Any]:
        """Resolve only identities supported by explicit source evidence."""
        selected = SOURCES if sources is None else tuple(dict.fromkeys(sources))
        if not identifier.strip() or not selected or any(source not in SOURCES for source in selected):
            raise ValueError("identifier and valid sources are required")
        identifier = identifier.strip()
        if identifier.startswith(MDR_V2_PREFIXES):
            if "mdr" not in selected:
                return {"status": "NOT_FOUND", "identifier": identifier, "candidates": [],
                        "source_status": {source: "not_applicable" for source in selected}, "complete": True}
            try:
                if identifier.startswith(PROCESS_PREFIX):
                    record = await self.process.record(identifier)
                    revision = record["process_revision"]
                    release = record["publication_release"]
                elif identifier.startswith("mdr:diagram:v2:"):
                    record = await self.call("mdr", "get_diagram_provenance", {"diagram_id": identifier})
                    revision = record["diagram_revision"]
                    release = record.get("publication_release")
                elif identifier.startswith("mdr:section:v2:"):
                    record = await self.call("mdr", "resolve_section", {"section_id": identifier})
                    revision = record["snapshot_id"]
                    release = None
                else:
                    rows = await self.call("mdr", "list_mdrs", {})
                    record = next((row for row in rows if row.get("document_id") == identifier), None)
                    if record is None:
                        return {"status": "NOT_FOUND", "identifier": identifier, "candidates": [],
                                "source_status": {"mdr": "available"}, "complete": True}
                    revision = record["source_revision"]
                    release = None
                return {"status": "EXACT", "identifier": identifier,
                        "candidates": [{"source_id": "mdr", "canonical_identifier": identifier,
                                        "source_record_id": identifier, "source_revision": record.get("source_revision"),
                                        "entity_revision": revision, "publication_release": release,
                                        "evidence_id": identifier, "resolution_method": "PERSISTENT_SOURCE_ID",
                                        "relationship_assertion": "EXACT"}],
                        "source_status": {"mdr": "available"}, "complete": True}
            except Exception as exc:
                return {"status": "UNAVAILABLE", "identifier": identifier, "candidates": [],
                        "source_status": {"mdr": f"unavailable:{type(exc).__name__}"}, "complete": False}
        if self.identity.is_logical(identifier):
            if "ecore" not in selected:
                return {"status": "NOT_FOUND", "identifier": identifier, "candidates": [],
                        "source_status": {source: "not_applicable" for source in selected}, "complete": True}
            try:
                record = await self.fetch(identifier)
                if record.get("found", True) is False:
                    raise ValueError("Logical Ecore object is not in the current source release")
                return {"status": "EXACT", "identifier": identifier,
                        "candidates": [{"source_id": "ecore", "canonical_identifier": identifier,
                                        "source_record_id": record["metadata"].get("source_record_id"),
                                        "source_revision": record["metadata"].get("source_revision"),
                                        "evidence_id": identifier, "resolution_method": "LOGICAL_RESOURCE_MAP",
                                        "relationship_assertion": "EXACT"}],
                        "source_status": {"ecore": "available"}, "complete": True}
            except Exception as exc:
                return {"status": "UNAVAILABLE", "identifier": identifier, "candidates": [],
                        "source_status": {"ecore": f"unavailable:{type(exc).__name__}"}, "complete": False}
        if _MESSAGE_ID.fullmatch(identifier):
            canonical = identifier.lower()
            candidates: list[dict[str, Any]] = []
            related_versions: list[dict[str, Any]] = []
            statuses: dict[str, str] = {}
            for source in selected:
                try:
                    if source == "ecore":
                        exact, related, incomplete = await self.exact_ecore_message(canonical)
                        candidates.extend({"source_id": "ecore", "canonical_identifier": canonical,
                                           "source_record_id": item["source_record_id"],
                                           "source_revision": item["source_revision"],
                                           "evidence_id": item["id"], "resolution_method": "FOUR_COMPONENT_MATCH",
                                           "relationship_assertion": "EXACT"} for item in exact)
                        related_versions.extend({"source_id": "ecore", "identifier": item["identifier"],
                                                 "evidence_id": item["id"],
                                                 "source_revision": item["source_revision"],
                                                 "relationship_assertion": "RELATED_VERSION"}
                                                for item in related)
                    else:
                        exact, incomplete = await self.exact_mdr_sections(canonical, 100)
                        candidates.extend({"source_id": "mdr", "canonical_identifier": canonical,
                                           "source_record_id": item["source_record_id"],
                                           "source_revision": item["source_revision"],
                                           "evidence_id": item["id"],
                                           "resolution_method": "LITERAL_SECTION_MENTION",
                                           "relationship_assertion": "DOCUMENTS_IDENTIFIER"}
                                          for item in exact)
                    statuses[source] = "incomplete" if incomplete else "available"
                except Exception as exc:
                    statuses[source] = f"unavailable:{type(exc).__name__}"
            model_count = sum(item["source_id"] == "ecore" for item in candidates)
            status = ("AMBIGUOUS" if model_count > 1 else "EXACT" if model_count == 1 else
                      "NORMALISED" if candidates else "UNAVAILABLE" if all(
                          value.startswith("unavailable") for value in statuses.values()) else
                      "INCOMPLETE" if any(value != "available" for value in statuses.values()) else
                      "NOT_FOUND")
            return {"status": status, "identifier": identifier, "identifier_type":
                    "message_definition_identifier", "candidates": candidates,
                    "related_versions": related_versions, "source_status": statuses,
                    "complete": all(value == "available" for value in statuses.values())}
        if identifier.startswith("mdr:"):
            decode_mdr_id(identifier)
        candidates: list[dict[str, Any]] = []
        statuses: dict[str, str] = {}
        for source in selected:
            try:
                if source == "mdr":
                    if identifier.startswith("mdr:"):
                        record = await self.fetch(identifier)
                        candidates.append({"source_id": "mdr", "canonical_identifier": identifier,
                                           "source_record_id": record["metadata"]["source_record_id"],
                                           "source_revision": record["metadata"]["source_revision"],
                                           "evidence_id": identifier, "resolution_method": "SOURCE_QUALIFIED_ID",
                                           "relationship_assertion": "EXACT"})
                    elif _MESSAGE_ID.fullmatch(identifier):
                        rows = await self.call("mdr", "search_mdr", {
                            "query": mdr_query(identifier), "msg_id": identifier.lower(), "limit": 20})
                        for row in rows:
                            candidates.append({"source_id": "mdr", "canonical_identifier": identifier.lower(),
                                               "source_record_id": str(row["section_id"]),
                                               "source_revision": row["source_revision"],
                                               "evidence_id": encode_mdr_id(row),
                                               "resolution_method": "EXACT_MESSAGE_ID_IN_DOCUMENT",
                                               "relationship_assertion": "DOCUMENTS_IDENTIFIER"})
                    else:
                        statuses[source] = "not_applicable"
                        continue
                elif not identifier.startswith("mdr:"):
                    record = await self.fetch(identifier)
                    if record.get("found", True):
                        revision = record.get("metadata", {}).get("source_revision")
                        logical_id = self.identity.public_id(record["id"], revision) if revision else None
                        public_id = logical_id or record["id"]
                        candidates.append({"source_id": "ecore", "canonical_identifier": public_id,
                                           "source_record_id": public_id,
                                           "source_revision": revision,
                                           "evidence_id": public_id,
                                           "resolution_method": "LOGICAL_RESOURCE_MAP" if logical_id else "EXACT_SOURCE_ID",
                                           "relationship_assertion": "EXACT"})
                    elif record.get("matches"):
                        for match in record["matches"]:
                            candidates.append({"source_id": "ecore", "canonical_identifier": match,
                                               "source_record_id": match, "source_revision": None,
                                               "evidence_id": None,
                                               "resolution_method": "AMBIGUOUS_XMI_ID",
                                               "relationship_assertion": "UNRESOLVED_CANDIDATE"})
                    else:
                        classifier = await self.call("ecore", "describe_type", {"type_id": identifier})
                        if isinstance(classifier, dict) and classifier.get("id"):
                            candidates.append({"source_id": "ecore", "canonical_identifier": classifier["id"],
                                               "source_record_id": classifier["id"], "source_revision": None,
                                               "evidence_id": classifier["id"],
                                               "resolution_method": "EXACT_CLASSIFIER_NAME",
                                               "relationship_assertion": "EXACT"})
                else:
                    statuses[source] = "not_applicable"
                    continue
                statuses[source] = "available"
            except Exception as exc:
                statuses[source] = f"unavailable:{type(exc).__name__}"
        applicable = [value for value in statuses.values() if value != "not_applicable"]
        status = ("UNAVAILABLE" if applicable and all(value.startswith("unavailable") for value in applicable) else
                  "AMBIGUOUS" if len(candidates) > 1 else
                  "EXACT" if len(candidates) == 1 and candidates[0]["relationship_assertion"] == "EXACT" else
                  "NORMALISED" if candidates else "NOT_FOUND")
        return {"status": status, "identifier": identifier, "candidates": candidates,
                "source_status": statuses,
                "complete": all(value in ("available", "not_applicable") for value in statuses.values())}

    async def trace_path(self, start_identifier: str, end_identifier: str, direction: str = "both",
                         max_depth: int = 5, max_paths: int = 20,
                         reference_types: list[str] | None = None) -> dict[str, Any]:
        """Find explicit Ecore graph paths within the upstream's bounded neighborhood."""
        if direction not in ("both", "out", "in") or not 0 <= max_depth <= 5 or not 1 <= max_paths <= 20:
            raise ValueError("direction must be both/out/in, max_depth 0..5, max_paths 1..20")
        if start_identifier.startswith("mdr:") or end_identifier.startswith("mdr:"):
            return await self._cross_source_trace(start_identifier, end_identifier, direction, max_paths)

        async def root(identifier: str) -> str | None:
            upstream_id = self.identity.upstream_id(identifier) if self.identity.is_logical(identifier) else identifier
            response = await self.call("ecore", "get_neighborhood", {
                "element_id": upstream_id, "direction": "both", "depth": 0, "limit": 1})
            nodes = response.get("nodes", []) if isinstance(response, dict) else []
            return nodes[0]["id"] if nodes else None

        try:
            start, end = await asyncio.gather(root(start_identifier), root(end_identifier))
            if start is None or end is None:
                return {"status": "INSUFFICIENT_EVIDENCE", "paths": [], "complete": False,
                        "reason": "One or both Ecore identifiers could not be resolved"}
            graph = await self.call("ecore", "get_neighborhood", {
                "element_id": start, "direction": direction, "reference_types": reference_types,
                "depth": max_depth, "limit": 500})
        except Exception as exc:
            return {"status": "SOURCE_UNAVAILABLE", "paths": [], "complete": False,
                    "error_type": type(exc).__name__}
        nodes = {node["id"]: node for node in graph.get("nodes", [])}
        def public_graph_id(graph_id: str) -> str:
            revision = nodes[graph_id].get("source_revision")
            return self.identity.public_id(graph_id, revision) or graph_id if revision else graph_id
        edges = graph.get("edges", [])
        adjacency: dict[str, list[tuple[str, dict, str]]] = {key: [] for key in nodes}
        for edge in edges:
            source, target = edge["source"], edge["target"]
            if direction in ("both", "out") and source in adjacency and target in adjacency:
                adjacency[source].append((target, edge, "outbound"))
            if direction in ("both", "in") and target in adjacency and source in adjacency:
                adjacency[target].append((source, edge, "inbound"))
        for choices in adjacency.values():
            choices.sort(key=lambda item: (item[0], item[1]["reference_type"], item[1].get("index", 0)))
        queue = deque([(start, [], frozenset({start}))])
        paths = []
        while queue and len(paths) < max_paths:
            current, steps, visited = queue.popleft()
            if current == end:
                raw = json.dumps(steps, sort_keys=True, separators=(",", ":"))
                paths.append({"path_id": hashlib.sha256(raw.encode()).hexdigest()[:24], "steps": steps})
                continue
            if len(steps) >= max_depth:
                continue
            for neighbor, edge, travel in adjacency.get(current, []):
                if neighbor in visited:
                    continue
                step = {"sequence": len(steps) + 1, "source_id": public_graph_id(current),
                        "target_id": public_graph_id(neighbor), "reference": edge["reference_type"],
                        "direction": travel, "containment": edge.get("containment", False),
                        "assertion_type": "explicit", "evidence_source": "ecore",
                        "source_revision": nodes[current].get("source_revision"),
                        "edge_index": edge.get("index")}
                queue.append((neighbor, [*steps, step], visited | {neighbor}))
        if paths:
            path_limit_reached = len(paths) >= max_paths and bool(queue)
            return {"status": "RESOLVED", "paths": paths, "complete": False,
                    "truncated": bool(graph.get("truncated", False) or path_limit_reached),
                    "path_limit_reached": path_limit_reached,
                    "depth_limit_reached": max_depth < 5,
                    "effective_bounds": {"max_depth": max_depth, "max_paths": max_paths,
                                         "upstream_node_limit": 500},
                    "source_revision": nodes[start].get("source_revision")}
        return {"status": "UNRESOLVED_REFERENCE" if graph.get("unresolved") else "SEARCH_LIMIT_REACHED",
                "paths": [], "complete": False, "truncated": graph.get("truncated", False),
                "path_limit_reached": False, "depth_limit_reached": True,
                "effective_bounds": {"max_depth": max_depth, "max_paths": max_paths,
                                     "upstream_node_limit": 500},
                "reason": "No path was established within the bounded upstream neighborhood"}

    async def _cross_source_trace(self, start: str, end: str, direction: str,
                                  max_paths: int) -> dict[str, Any]:
        """Traverse only reviewed mappings whose endpoint releases still match."""
        paths = []
        for mapping in self.mappings.for_entity(start):
            source, target = mapping["source"], mapping["target"]
            if source["entity_id"] == start and target["entity_id"] == end:
                travel = "outbound"
            elif target["entity_id"] == start and source["entity_id"] == end:
                travel = "inbound"
            else:
                continue
            if ((direction == "out" and travel != "outbound")
                    or (direction == "in" and travel != "inbound")):
                continue
            if not self.mappings.usable(mapping):
                continue
            try:
                current = await self.mapping_current(mapping)
            except RuntimeError as exc:
                return {"status": "SOURCE_UNAVAILABLE", "paths": [], "complete": False,
                        "error_type": type(exc).__name__,
                        "reason": "Mapping source revisions could not be verified"}
            if not current:
                continue
            step = {"sequence": 1, "source_id": start, "target_id": end,
                    "reference": mapping["predicate"], "direction": travel,
                    "assertion_type": "EXPLICIT_MAPPING", "evidence_source": "proxy_mapping_registry",
                    "mapping_id": mapping["mapping_id"], "mapping_revision": mapping["mapping_revision"],
                    "evidence_refs": mapping["evidence_refs"],
                    "source_revision": (source if travel == "outbound" else target)["entity_revision"],
                    "target_revision": (target if travel == "outbound" else source)["entity_revision"],
                    "release_correspondence": mapping["release_correspondence"],
                    "release_evidence": mapping.get("release_evidence")}
            digest = hashlib.sha256(json.dumps(step, sort_keys=True).encode()).hexdigest()[:24]
            paths.append({"path_id": digest, "steps": [step]})
            if len(paths) >= max_paths:
                break
        return {"status": "RESOLVED" if paths else "INSUFFICIENT_EVIDENCE",
                "paths": paths, "complete": False, "truncated": len(paths) >= max_paths,
                "path_limit_reached": len(paths) >= max_paths,
                "depth_limit_reached": False,
                "effective_bounds": {"max_paths": max_paths, "mapping_scope": "direct"},
                "reason": "Only reviewed, release-compatible direct mappings are traversed"
                if paths else "No verified release-compatible mapping joins these identifiers"}

    async def mapping_current(self, mapping: dict[str, Any]) -> bool:
        """Check an approved record against both current source revisions."""
        if not self.mappings.usable(mapping):
            return False
        source, target = mapping["source"], mapping["target"]
        if not source["entity_id"].startswith(("mdr:diagram:v2:", PROCESS_PREFIX)):
            return False
        try:
            if source["entity_id"].startswith(PROCESS_PREFIX):
                provenance = await self.process.record(source["entity_id"])
                source_current = provenance["process_revision"] == source["entity_revision"]
                release = provenance["publication_release"]
                evidence = mapping.get("release_evidence") or {}
                source_current = (source_current and release.get("status") == "SOURCE_DOCUMENTED"
                                  and evidence.get("source_release") == release.get("value")
                                  and evidence.get("target_revision") == target["entity_revision"]
                                  and bool(evidence.get("basis")))
            else:
                diagram_id = source["entity_id"].split("#element:", 1)[0]
                provenance = await self.call("mdr", "get_diagram_provenance", {
                    "diagram_id": diagram_id, "diagram_revision": source["entity_revision"]})
                source_current = provenance.get("diagram_revision") == source["entity_revision"]
            model = await self.fetch(target["entity_id"])
            return (source_current
                    and model.get("found", True) is not False
                    and model.get("metadata", {}).get("source_revision") == target["entity_revision"])
        except ValueError:
            return False
        except Exception as exc:
            raise RuntimeError("Mapping source revision check failed") from exc

    async def diagram_elements(self, diagram_id: str, diagram_revision: str | None = None,
                               sources: list[str] | None = None,
                               target_release: str | None = None) -> dict[str, Any]:
        """Compose native parsed elements with reviewed cross-source assertions."""
        if sources is not None and (not sources or any(source not in SOURCES for source in sources)):
            raise ValueError("sources must contain ecore, mdr, or both")
        arguments = {"diagram_id": diagram_id, "diagram_revision": diagram_revision}
        diagram, parsed = await asyncio.gather(
            self.call("mdr", "get_diagram", arguments), self.call("mdr", "parse_diagram", arguments))
        if diagram["diagram_revision"] != parsed["diagram_revision"]:
            raise RuntimeError("MDR diagram changed during resolution")
        elements = []
        for kind, values in (("participant", parsed.get("participants", [])),
                             ("message", parsed.get("messages", [])),
                             ("relation", parsed.get("relations", []))):
            for index, value in enumerate(values):
                key = f"{kind}:{index}"
                scoped = f"{diagram_id}#element:{key}"
                records = self.mappings.for_entity(scoped)
                candidates = []
                for record in records:
                    opposite = record["target"] if record["source"]["entity_id"] == scoped else record["source"]
                    if opposite["source_id"] != "ecore":
                        continue
                    approved = (self.mappings.usable(record, source_revision=diagram["diagram_revision"],
                                                      target_revision=target_release)
                                and (target_release is None or opposite["entity_revision"] == target_release))
                    if approved:
                        approved = await self.mapping_current(record)
                    candidates.append({"identifier": opposite["entity_id"],
                                       "source_id": "ecore", "mapping_id": record["mapping_id"],
                                       "assertion_status": "EXPLICIT_MAPPING" if approved else "CANDIDATE",
                                       "source_revision": opposite["entity_revision"],
                                       "evidence_refs": record["evidence_refs"]})
                elements.append({"element_key": key, "diagram_value": value,
                                 "candidates": candidates,
                                 "assertion_status": "EXPLICIT_MAPPING" if any(
                                     item["assertion_status"] == "EXPLICIT_MAPPING" for item in candidates)
                                 else "UNRESOLVED"})
        resolved = sum(item["assertion_status"] == "EXPLICIT_MAPPING" for item in elements)
        return {"diagram_id": diagram_id, "diagram_revision": diagram["diagram_revision"],
                "status": "RESOLVED" if elements and resolved == len(elements) else "INSUFFICIENT_EVIDENCE",
                "complete": bool(elements) and resolved == len(elements), "elements": elements,
                "source_revisions": {"mdr": diagram["source_revision"], "ecore": target_release},
                "publication_release": diagram.get("publication_release"),
                "parse_status": parsed.get("parse_status"),
                "mapping_registry_version": self.mappings.version}

    async def reconcile_diagram(self, diagram_id: str, diagram_revision: str | None = None,
                                target_release: str | None = None,
                                include_trace: bool = False) -> dict[str, Any]:
        arguments = {"diagram_id": diagram_id, "diagram_revision": diagram_revision}
        native, resolution = await asyncio.gather(
            self.call("mdr", "compare_diagram_narrative", arguments),
            self.diagram_elements(diagram_id, diagram_revision, target_release=target_release))
        if native["diagram_revision"] != resolution["diagram_revision"]:
            raise RuntimeError("MDR source findings changed during reconciliation")
        findings = []
        for element in resolution["elements"]:
            for candidate in element["candidates"]:
                if candidate["assertion_status"] == "EXPLICIT_MAPPING":
                    finding = {"kind": "GOVERNED_CROSS_SOURCE_MAPPING",
                               "element_key": element["element_key"], **candidate}
                    if include_trace:
                        finding["trace"] = await self._cross_source_trace(
                            f"{diagram_id}#element:{element['element_key']}",
                            candidate["identifier"], "out", 1)
                    findings.append(finding)
        return {"diagram_id": diagram_id, "diagram_revision": resolution["diagram_revision"],
                "status": "RESOLVED" if resolution["complete"] else "PARTIAL",
                "source_local_findings": native["findings"],
                "cross_source_findings": findings,
                "fidelity_status": native.get("fidelity_status", "NOT_ASSESSED"),
                "resolution": resolution, "complete": resolution["complete"]}

    async def diagram_provenance(self, diagram_id: str, diagram_revision: str | None = None,
                                 include_mappings: bool = True) -> dict[str, Any]:
        native = await self.call("mdr", "get_diagram_provenance", {
            "diagram_id": diagram_id, "diagram_revision": diagram_revision})
        return {"diagram_id": diagram_id, "diagram_revision": native["diagram_revision"],
                "upstream_provenance": native,
                "mapping_lineage": [{"mapping_id": row["mapping_id"],
                                     "mapping_revision": row["mapping_revision"],
                                     "lifecycle_status": row["lifecycle_status"],
                                     "assertion_status": row["assertion_status"],
                                     "evidence_refs": row["evidence_refs"]}
                                    for row in self.mappings.records
                                    if include_mappings and row["source"]["entity_id"].startswith(diagram_id)],
                "mapping_registry_version": self.mappings.version}

    async def related_evidence(self, identifier: str, target_release: str | None = None) -> dict[str, Any]:
        if not identifier.strip():
            raise ValueError("identifier must not be blank")
        relations, candidates = [], []
        records = self.mappings.for_entity(identifier)
        if identifier.startswith("mdr:diagram:v2:") and "#element:" not in identifier:
            records.extend(row for row in self.mappings.records
                           if row["source"]["entity_id"].startswith(identifier + "#element:")
                           and row not in records)
        for record in records:
            source, target = record["source"], record["target"]
            other = target if source["entity_id"] == identifier else source
            if identifier == source["entity_id"] or source["entity_id"].startswith(identifier + "#element:"):
                other = target
            item = {"mapping_id": record["mapping_id"], "predicate": record["predicate"],
                    "source_entity_id": source["entity_id"],
                    "target_id": other["entity_id"], "target_source": other["source_id"],
                    "target_revision": other["entity_revision"],
                    "release_correspondence": record["release_correspondence"],
                    "assertion_status": record["assertion_status"],
                    "evidence_refs": record["evidence_refs"]}
            if (target_release is None or record["target"]["entity_revision"] == target_release) and await self.mapping_current(record):
                relations.append(item)
            else:
                candidates.append(item)
        return {"identifier": identifier, "status": "RESOLVED" if relations else "INSUFFICIENT_EVIDENCE",
                "relationships": relations, "candidates": candidates, "complete": False,
                "mapping_registry_version": self.mappings.version}

    async def coverage(self) -> dict[str, Any]:
        """Report source populations without inventing cross-source mappings."""
        async def ecore() -> dict[str, Any]:
            async with asyncio.timeout(self.timeout):
                async with Client(self.config.upstreams["ecore"], timeout=self.timeout,
                                  init_timeout=self.timeout) as client:
                    parts = await client.read_resource("ecore://schema")
            if not parts or not hasattr(parts[0], "text"):
                raise RuntimeError("Ecore schema resource is not text")
            schema = json.loads(parts[0].text)
            unresolved = schema["coverage"]["unresolved"]
            return {"status": "available", "source_revision": schema.get("source_revision"),
                    "objects": schema["coverage"]["objects"], "edges": schema["coverage"]["edges"],
                    "unresolved_references": unresolved,
                    "unresolved_reference_analysis": {
                        "status": "NOT_ASSESSED", "count": unresolved,
                        "classification": "NOT_ASSESSABLE",
                        "reason": "The upstream schema supplies a count without per-reference evidence or optionality"}}

        async def mdr() -> dict[str, Any]:
            rows, summary = await asyncio.gather(
                self.call("mdr", "list_mdrs", {}), self.call("mdr", "get_inventory_summary", {}))
            consistent = summary.get("complete") is True and summary.get("total_documents") == len(rows)
            return {"status": "available" if consistent else "incomplete",
                    "source_revision": rows[0].get("source_revision") if rows else None,
                    "snapshot_id": summary.get("snapshot_id"),
                    "documents": len(rows), "diagrams": summary.get("total_diagrams"),
                    "diagram_inventory_complete": summary.get("complete"),
                    "diagram_inventory_errors": summary.get("errors", []),
                    "by_type": summary.get("by_type", {}),
                    "by_domain": summary.get("by_domain", {}),
                    "by_syntax_status": summary.get("by_syntax_status", {}),
                    "by_original_asset_status": summary.get("by_original_asset_status", {})}

        outcomes = await asyncio.gather(ecore(), mdr(), return_exceptions=True)
        sources = {source: outcome if not isinstance(outcome, BaseException) else
                   {"status": "unavailable", "error_type": type(outcome).__name__}
                   for source, outcome in zip(SOURCES, outcomes, strict=True)}
        available = sum(value["status"] == "available" for value in sources.values())
        approved = [row for row in self.mappings.records if self.mappings.usable(row)]
        assessed_diagrams = {row["source"]["entity_id"].split("#element:", 1)[0]
                             for row in self.mappings.records
                             if row["source"]["entity_id"].startswith("mdr:diagram:v2:")}
        total_diagrams = sources["mdr"].get("diagrams")
        return {"status": "available" if available == 2 else "partial" if available else "unavailable",
                "sources": sources, "cross_source_mappings": {
                    "status": "PARTIAL" if self.mappings.records else "NOT_ASSESSED",
                    "registry_version": self.mappings.version,
                    "mapping_records": len(self.mappings.records),
                    "approved_records": len(approved),
                    "approved_current_revision_status": "NOT_CHECKED",
                    "candidate_records": len(self.mappings.records) - len(approved),
                    "assessed_diagrams": len(assessed_diagrams),
                    "total_diagrams": total_diagrams,
                    "unassessed_diagrams": max(0, total_diagrams - len(assessed_diagrams))
                    if isinstance(total_diagrams, int) else None,
                    "reason": "Unassessed diagrams are not assumed to lack a model counterpart"}}
