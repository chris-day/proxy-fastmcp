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

from fastmcp import Client

from .config import Config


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
_MENTIONED_MESSAGE_ID = re.compile(r"\b[a-z]{4}\.\d{3}(?:\.\d{3}\.\d{2})?\b", re.IGNORECASE)
_MESSAGE_NAME = re.compile(
    r"\b[A-Z][A-Za-z0-9]*(?:Instruction|Report|Confirmation|Notification|Request|Response|Advice)\b"
)


def section_associations(section: dict[str, Any]) -> dict[str, Any]:
    """Separate literal section mentions from the MDR index's document-wide IDs."""
    content = section["content"]
    section_ids = sorted({match.group().lower() for match in _MENTIONED_MESSAGE_ID.finditer(content)})
    names = sorted(set(_MESSAGE_NAME.findall(content)))
    document_ids = sorted(set(filter(None, section.get("msg_ids", "").split(","))))
    return {
        "document_message_ids": document_ids,
        "section_message_ids": section_ids,
        "referenced_messages": [{"name": name, "scope": "section_text",
                                 "method": "literal_text_mention", "version_status": "UNRESOLVED"}
                                for name in names],
        "resolved_message_ids": [],
        "candidate_message_ids": [],
        "association_scope": "section_text_and_document_index",
    }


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
        """Return sections that literally contain the full ID, not document-wide tags."""
        rows = await self.call("mdr", "search_mdr", {
            "query": mdr_query(identifier), "msg_id": identifier.lower(), "limit": 100})

        async def verify(row: dict[str, Any]) -> dict[str, Any] | None:
            section = await self.call("mdr", "read_section", {"section_id": row["section_id"]})
            if not isinstance(section, dict) or section.get("rel_path") != row["rel_path"]:
                raise RuntimeError("MDR identifier candidate no longer matches its section")
            if identifier.lower() not in section_associations(section)["section_message_ids"]:
                return None
            return {"id": encode_mdr_id(row),
                    "title": row["heading_path"] or row["doc_title"] or row["rel_path"],
                    "url": row["citation_url"], "source_id": "mdr",
                    "source_record_id": str(row["section_id"]),
                    "source_revision": row["source_revision"], "rel_path": row["rel_path"],
                    "match_status": "EXACT_SECTION_MENTION"}

        checked = await asyncio.gather(*(verify(row) for row in rows))
        return [item for item in checked if item is not None][:limit], len(rows) == 100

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
            return ([{"id": encode_mdr_id(row), "title": row["heading_path"] or row["doc_title"] or row["rel_path"],
                      "url": row["citation_url"], "source_id": "mdr", "source_record_id": str(row["section_id"]),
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
            return {
                "id": identifier,
                "title": section["heading_path"] or section["doc_title"] or section["rel_path"],
                "text": section["content"],
                "url": section["citation_url"],
                "metadata": {"source_id": "mdr", "source_record_id": str(section["section_id"]),
                             "source_revision": section["source_revision"], "rel_path": section["rel_path"],
                             "msg_ids": section["msg_ids"], "msg_ids_scope": "document",
                             "authority": "authoritative", **section_associations(section)},
            }
        response = await self.call("ecore", "fetch", {"id": identifier})
        if not isinstance(response, dict):
            raise RuntimeError("Ecore fetch returned an invalid response")
        metadata = response.get("metadata")
        if isinstance(metadata, dict):
            response = {**response, "metadata": {**metadata, "source_id": "ecore", "authority": "authoritative"}}
        return response

    async def resolve_identifier(self, identifier: str, sources: list[str] | None = None) -> dict[str, Any]:
        """Resolve only identities supported by explicit source evidence."""
        selected = SOURCES if sources is None else tuple(dict.fromkeys(sources))
        if not identifier.strip() or not selected or any(source not in SOURCES for source in selected):
            raise ValueError("identifier and valid sources are required")
        identifier = identifier.strip()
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
                        candidates.append({"source_id": "ecore", "canonical_identifier": record["id"],
                                           "source_record_id": record["id"],
                                           "source_revision": record.get("metadata", {}).get("source_revision"),
                                           "evidence_id": record["id"],
                                           "resolution_method": "EXACT_SOURCE_ID",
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
            return {"status": "INSUFFICIENT_EVIDENCE", "paths": [], "complete": False,
                    "reason": "No governed cross-source mapping is configured"}

        async def root(identifier: str) -> str | None:
            response = await self.call("ecore", "get_neighborhood", {
                "element_id": identifier, "direction": "both", "depth": 0, "limit": 1})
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
                step = {"sequence": len(steps) + 1, "source_id": current,
                        "target_id": neighbor, "reference": edge["reference_type"],
                        "direction": travel, "containment": edge.get("containment", False),
                        "assertion_type": "explicit", "evidence_source": "ecore",
                        "source_revision": nodes[current].get("source_revision"),
                        "edge_index": edge.get("index")}
                queue.append((neighbor, [*steps, step], visited | {neighbor}))
        if paths:
            return {"status": "RESOLVED", "paths": paths, "complete": False,
                    "truncated": graph.get("truncated", False),
                    "source_revision": nodes[start].get("source_revision")}
        return {"status": "UNRESOLVED_REFERENCE" if graph.get("unresolved") else "SEARCH_LIMIT_REACHED",
                "paths": [], "complete": False, "truncated": graph.get("truncated", False),
                "reason": "No path was established within the bounded upstream neighborhood"}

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
            return {"status": "available", "source_revision": schema.get("source_revision"),
                    "objects": schema["coverage"]["objects"], "edges": schema["coverage"]["edges"],
                    "unresolved_references": schema["coverage"]["unresolved"]}

        async def mdr() -> dict[str, Any]:
            rows = await self.call("mdr", "list_mdrs", {})
            return {"status": "available", "source_revision": rows[0].get("source_revision") if rows else None,
                    "documents": len(rows)}

        outcomes = await asyncio.gather(ecore(), mdr(), return_exceptions=True)
        sources = {source: outcome if not isinstance(outcome, BaseException) else
                   {"status": "unavailable", "error_type": type(outcome).__name__}
                   for source, outcome in zip(SOURCES, outcomes, strict=True)}
        available = sum(value["status"] == "available" for value in sources.values())
        return {"status": "available" if available == 2 else "partial" if available else "unavailable",
                "sources": sources, "cross_source_mappings": {"status": "NOT_ASSESSED",
                                                       "reason": "No governed mapping registry exists"}}
