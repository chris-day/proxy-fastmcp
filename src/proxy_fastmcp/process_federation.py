"""Read-only coordination of native MDR process records and Ecore evidence."""

import hashlib
import json
import re
from collections import deque
from typing import Any


PROCESS_PREFIX = "mdr:businessprocess:v2:"
GENERIC_NAMES = {"report", "create", "update", "delete", "share", "process", "application"}
CONTEXT_WORDS = {"bank", "investment", "fund", "cash", "payment", "securities", "account", "management"}


def normalise_label(value: str) -> str:
    """Compare labels without changing the source-owned label in a record."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", value)
    spaced = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", spaced)
    return " ".join(re.findall(r"[a-z0-9]+", spaced.casefold()))


def _attribute(node: dict[str, Any], name: str) -> str:
    value = node.get("attributes", {}).get(name, {}).get("value")
    return value if isinstance(value, str) else ""


class ProcessFederation:
    def __init__(self, federation: Any) -> None:
        self.f = federation

    async def record(self, identifier: str, revision: str | None = None) -> dict[str, Any]:
        if not identifier.startswith(PROCESS_PREFIX) or len(identifier) > 256:
            raise ValueError("A persistent MDR Business Process ID is required")
        record = await self.f.call("mdr", "get_business_process", {
            "business_process_id": identifier, "process_revision": revision})
        if (not isinstance(record, dict) or record.get("business_process_id") != identifier
                or not isinstance(record.get("process_revision"), str)
                or not isinstance(record.get("snapshot_id"), str)):
            raise RuntimeError("MDR Business Process contract returned an invalid record")
        if revision is not None and record["process_revision"] != revision:
            raise RuntimeError("MDR Business Process revision changed during retrieval")
        return record

    async def fetch(self, identifier: str) -> dict[str, Any]:
        record = await self.record(identifier)
        text = json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2)
        if len(text.encode()) > 1_000_000:
            raise RuntimeError("MDR Business Process exceeds the proxy response limit")
        return {"id": identifier, "title": record["source_name"], "text": text,
                "url": record["citation_url"],
                "metadata": {"source_id": "mdr", "evidence_type": "business_process_occurrence",
                             "authority": "authoritative_documentary_evidence",
                             "source_record_id": identifier,
                             "process_revision": record["process_revision"],
                             "snapshot_id": record["snapshot_id"],
                             "source_revision": record["source_revision"],
                             "publication_release": record["publication_release"],
                             "document_id": record["document_id"],
                             "section_id": record["section_id"],
                             "evidence": record["evidence"]}}

    async def resolve(self, identifier: str, revision: str | None = None,
                      max_candidates: int = 20, include_evidence: bool = True) -> dict[str, Any]:
        if type(max_candidates) is not int or not 1 <= max_candidates <= 50:
            raise ValueError("max_candidates must be 1..50")
        process = await self.record(identifier, revision)
        raw_name = process["source_name"]
        label = normalise_label(process["name"])
        release = process["publication_release"]
        result = {"business_process_id": identifier, "process_revision": process["process_revision"],
                  "source_name": raw_name, "normalised_name": label,
                  "classification": process["classification"],
                  "classification_status": process["classification_status"],
                  "scope_status": process["scope_status"],
                  "document_id": process["document_id"], "snapshot_id": process["snapshot_id"],
                  "source_revision": process["source_revision"],
                  "publication_release": release, "business_domain": process["business_domain"],
                  "source_evidence": process["evidence"] if include_evidence else [],
                  "candidates": [], "mapping_records": [], "complete": False,
                  "diagnostics": []}
        if process["classification"] != "BUSINESS_PROCESS":
            result.update(status="NOT_A_BUSINESS_PROCESS")
            result["diagnostics"].append("Native MDR occurrence is not classified as BUSINESS_PROCESS")
            return result
        if release.get("status") != "SOURCE_DOCUMENTED":
            result["diagnostics"].append("Publication release is not source-documented; approval is blocked")
        try:
            classifier = await self.f.call("ecore", "describe_type", {"type_id": "BusinessProcess"})
            type_id = classifier.get("id") if isinstance(classifier, dict) else None
            if not type_id or classifier.get("name") != "BusinessProcess":
                raise RuntimeError("Ecore BusinessProcess classifier unavailable")
            queries = [process["name"]]
            if " " in label and label.casefold() != process["name"].casefold():
                queries.append(label)
            rows: dict[str, dict[str, Any]] = {}
            window_full = False
            for query in dict.fromkeys(queries):
                found = await self.f.call("ecore", "search_elements", {
                    "query": query, "type_id": type_id, "limit": 100})
                batch = found.get("results", [])
                window_full |= len(batch) >= 100
                for row in batch:
                    if row.get("type_id") == type_id and isinstance(row.get("id"), str):
                        rows[row["id"]] = row
            context_text = " ".join(str(process.get(key) or "") for key in ("context", "business_domain"))
            context_text += " " + str(release.get("message_set") or "")
            context = set(normalise_label(context_text).split()) & CONTEXT_WORDS
            candidates = []
            for graph_id, row in rows.items():
                graph = await self.f.call("ecore", "get_neighborhood", {
                    "element_id": graph_id, "direction": "both", "depth": 0, "limit": 1})
                nodes = graph.get("nodes", [])
                if len(nodes) != 1 or nodes[0].get("type_id") != type_id:
                    continue
                node = nodes[0]
                model_name = _attribute(node, "name") or row.get("title", "")
                model_label = normalise_label(model_name)
                if model_label != label and label not in model_label:
                    continue
                neighborhood = await self.f.call("ecore", "get_neighborhood", {
                    "element_id": graph_id, "direction": "both", "depth": 1, "limit": 50})
                related_names = sorted({value for neighbor in neighborhood.get("nodes", [])
                                        if neighbor.get("id") != graph_id
                                        for value in [_attribute(neighbor, "name")]
                                        if value})
                model_context = set(normalise_label(" ".join([
                    model_name, _attribute(node, "definition"), _attribute(node, "description"),
                    *related_names])).split()) & CONTEXT_WORDS
                matches = sorted(context & model_context)
                bank_vs_fund = ({"bank"}, {"investment", "fund"})
                conflicts = (["bank_vs_investment_context"] if
                             any(context & left and model_context & right or
                                 context & right and model_context & left
                                 for left, right in (bank_vs_fund,)) else [])
                exact = model_name.casefold() == process["name"].casefold()
                method = "EXACT_LABEL" if exact else "CAMELCASE_NORMALISED" if model_label == label else "PARTIAL_LABEL"
                generic = label in GENERIC_NAMES
                score = ((100 if exact else 90 if model_label == label else 50)
                         + min(10, 2 * len(matches) + 6 * len(set(matches) & {"bank", "investment", "fund"}))
                         - 25 * len(conflicts))
                evidence = await self.f.call("ecore", "fetch", {"id": graph_id})
                if not isinstance(evidence, dict) or evidence.get("found", True) is False:
                    continue
                revision_id = row.get("source_revision") or evidence.get("metadata", {}).get("source_revision")
                logical = self.f.identity.public_id(graph_id, revision_id) if revision_id else None
                digest = hashlib.sha256((identifier + "\0" + process["process_revision"] + "\0" +
                                          evidence["id"] + "\0" + str(revision_id)).encode()).hexdigest()[:24]
                candidates.append({"candidate_id": "process-candidate:v1:" + digest,
                                   "ecore_evidence_id": evidence["id"], "ecore_logical_id": logical,
                                   "ecore_type_id": type_id, "ecore_name": model_name,
                                   "ecore_source_revision": revision_id,
                                   "match_method": method, "score": score,
                                   "context_matches": matches, "context_conflicts": conflicts,
                                   "related_model_names": related_names,
                                   "rationale": "Generic label needs contextual review" if generic else
                                   "Different source context needs review" if conflicts else
                                   "Label and available context support a review candidate",
                                   "assertion_status": "CANDIDATE",
                                   "release_compatibility": "UNRESOLVED",
                                   "ecore_evidence": {"id": evidence["id"], "title": evidence["title"],
                                                      "url": evidence.get("url")}
                                   if include_evidence else {"id": evidence["id"]}})
            candidates.sort(key=lambda c: (-c["score"], c["ecore_evidence_id"]))
            result["candidates"] = candidates[:max_candidates]
            result["complete"] = not window_full and len(candidates) <= max_candidates
            if window_full or len(candidates) > max_candidates:
                result["diagnostics"].append("Ecore candidate search was truncated; absence is unproven")
            result["ecore_source_revision"] = candidates[0]["ecore_source_revision"] if candidates else None
            result["status"] = "AMBIGUOUS" if len(candidates) > 1 and candidates[0]["score"] == candidates[1]["score"] else (
                "CANDIDATES" if candidates else "INSUFFICIENT_EVIDENCE")
        except Exception as exc:
            result["status"] = "SOURCE_UNAVAILABLE"
            result["diagnostics"].append(f"Ecore candidate discovery failed: {type(exc).__name__}")
        for mapping in self.f.mappings.for_entity(identifier):
            current = False
            if self.f.mappings.usable(mapping):
                try:
                    current = await self.f.mapping_current(mapping)
                except RuntimeError:
                    result["diagnostics"].append("Approved mapping could not be verified against both sources")
            result["mapping_records"].append({"mapping_id": mapping["mapping_id"],
                                              "lifecycle_status": mapping["lifecycle_status"],
                                              "predicate": mapping["predicate"],
                                              "target_id": mapping["target"]["entity_id"],
                                              "release_correspondence": mapping["release_correspondence"],
                                              "current": current,
                                              "evidence_refs": mapping["evidence_refs"]})
        if any(row["current"] for row in result["mapping_records"]):
            result["status"] = "RESOLVED_BY_APPROVED_MAPPING"
        return result

    async def reconcile(self, identifier: str, revision: str | None = None,
                        include_trace: bool = False) -> dict[str, Any]:
        process = await self.record(identifier, revision)
        resolution = await self.resolve(identifier, process["process_revision"])
        local = {"classification": process["classification"],
                 "classification_status": process["classification_status"],
                 "scope_status": process["scope_status"],
                 "field_status": process["field_status"],
                 "diagnostics": process.get("diagnostics", []),
                 "evidence": process["evidence"]}
        findings = []
        for mapping in resolution["mapping_records"]:
            if mapping["current"]:
                item = {"kind": "GOVERNED_CROSS_SOURCE_CORRESPONDENCE",
                        "mapping_id": mapping["mapping_id"], "predicate": mapping["predicate"],
                        "target_id": mapping["target_id"], "evidence_refs": mapping["evidence_refs"]}
                if include_trace:
                    item["trace"] = await self.f._cross_source_trace(identifier, mapping["target_id"], "out", 1)
                findings.append(item)
        return {"business_process_id": identifier, "process_revision": process["process_revision"],
                "snapshot_id": process["snapshot_id"],
                "status": "RESOLVED" if findings else "PARTIAL" if resolution["candidates"] else
                "SOURCE_UNAVAILABLE" if resolution["status"] == "SOURCE_UNAVAILABLE" else "INSUFFICIENT_EVIDENCE",
                "source_local_findings": local, "cross_source_findings": findings,
                "candidate_assessment": resolution,
                "model_assessment_status": "ASSESSED_BY_APPROVED_MAPPING" if findings else "NOT_ASSESSED",
                "complete": bool(findings) and resolution["complete"]}

    async def coverage(self) -> dict[str, Any]:
        async def mdr_inventory():
            summary = await self.f.call("mdr", "get_business_process_inventory_summary", {})
            if not isinstance(summary, dict) or not summary.get("snapshot_id"):
                raise RuntimeError("MDR process summary has no snapshot")
            identifiers: set[str] = set()
            cursor = None
            seen_cursors: set[str] = set()
            while True:
                page = await self.f.call("mdr", "list_business_processes", {
                    "limit": 200, "cursor": cursor, "snapshot_id": summary["snapshot_id"]})
                if (page.get("snapshot_id") != summary["snapshot_id"] or not page.get("complete")
                        or page.get("errors")):
                    raise RuntimeError("MDR process inventory is incomplete or changed during pagination")
                for item in page["items"]:
                    identifier = item["business_process_id"]
                    if identifier in identifiers:
                        raise RuntimeError("MDR process inventory repeated an ID")
                    identifiers.add(identifier)
                cursor = page.get("next_cursor")
                if cursor is None:
                    break
                if cursor in seen_cursors or len(seen_cursors) >= 1000:
                    raise RuntimeError("MDR process cursor repeated or exceeded page limit")
                seen_cursors.add(cursor)
            if len(identifiers) != summary.get("total_process_occurrences"):
                raise RuntimeError("MDR process inventory total differs from its summary")
            return summary, identifiers

        async def ecore_counts():
            from fastmcp import Client
            async with Client(self.f.config.upstreams["ecore"], timeout=self.f.timeout,
                              init_timeout=self.f.timeout) as client:
                parts = await client.read_resource("ecore://schema")
            schema = json.loads(parts[0].text)
            types = [key for key in schema["coverage"].get("objects_by_type", {}) if key.endswith("#BusinessProcess")]
            return {"status": "available", "source_revision": schema["source_revision"],
                    "business_process_instances": sum(schema["coverage"]["objects_by_type"][key] for key in types),
                    "denominator_kind": "loaded_Ecore_BusinessProcess_instances",
                    "unresolved_references": schema["coverage"]["unresolved"]}
        import asyncio
        results = await asyncio.gather(mdr_inventory(),
                                       ecore_counts(), return_exceptions=True)
        mdr, ecore = results
        summary, identifiers = mdr if not isinstance(mdr, BaseException) else (None, set())
        sources = {"mdr": {"status": "unavailable", "error_type": type(mdr).__name__}
                   if isinstance(mdr, BaseException) else
                   {"status": "available" if summary.get("complete") else "incomplete", **summary},
                   "ecore": {"status": "unavailable", "error_type": type(ecore).__name__}
                   if isinstance(ecore, BaseException) else ecore}
        total = summary.get("total_process_occurrences") if summary else None
        assessed_ids = {row["source"]["entity_id"] for row in self.f.mappings.records
                        if row["source"]["entity_id"] in identifiers}
        process_rows = [row for row in self.f.mappings.records
                        if row["source"]["entity_id"].startswith(PROCESS_PREFIX)]
        approved = [row for row in self.f.mappings.records
                    if row in process_rows
                    and self.f.mappings.usable(row)]
        return {"status": "available" if all(s["status"] == "available" for s in sources.values()) else
                "partial" if any(s["status"] == "available" for s in sources.values()) else "unavailable",
                "sources": sources,
                "denominators": {"mdr": "source_process_occurrences_in_snapshot",
                                 "ecore": "loaded_BusinessProcess_instances_in_source_revision"},
                "mapping_assessment": {"registry_version": self.f.mappings.version,
                                       "assessed_occurrences": len(assessed_ids),
                                       "unassessed_occurrences": max(0, total - len(assessed_ids))
                                       if isinstance(total, int) else None,
                                       "approved_records": len(approved),
                                       "approved_current_revision_status": "NOT_CHECKED",
                                       "candidate_records": len(process_rows) - len(approved),
                                       "explicit_unmatched": 0,
                                       "explicit_unmatched_status": "NOT_ASSESSED"}}

    async def trace(self, start: str, end: str, direction: str = "both",
                    max_depth: int = 5, max_paths: int = 20) -> dict[str, Any]:
        if direction not in ("both", "out", "in") or type(max_depth) is not int or not 0 <= max_depth <= 5 \
                or type(max_paths) is not int or not 1 <= max_paths <= 20:
            raise ValueError("Invalid process trace bounds")
        if start.startswith(PROCESS_PREFIX) and end.startswith("ecore:") or \
                end.startswith(PROCESS_PREFIX) and start.startswith("ecore:"):
            if max_depth == 0:
                return {"status": "SEARCH_LIMIT_REACHED", "paths": [], "complete": False,
                        "effective_bounds": {"max_depth": 0, "max_paths": max_paths}}
            result = await self.f._cross_source_trace(start, end, direction, max_paths)
            result["source_scope"] = "approved_direct_process_mapping"
            if (result["paths"] or max_depth < 2 or not start.startswith(PROCESS_PREFIX)
                    or direction == "in"):
                return result
            paths = []
            for mapping in self.f.mappings.for_entity(start):
                if not self.f.mappings.usable(mapping):
                    continue
                try:
                    current = await self.f.mapping_current(mapping)
                except RuntimeError:
                    return {"status": "SOURCE_UNAVAILABLE", "paths": [], "complete": False,
                            "reason": "Mapping source revisions could not be checked"}
                if not current:
                    continue
                mapped = mapping["target"]["entity_id"]
                head = await self.f._cross_source_trace(start, mapped, "out", 1)
                tail = await self.f.trace_path(mapped, end, direction="out",
                                               max_depth=max_depth - 1, max_paths=max_paths)
                for candidate in tail.get("paths", []):
                    steps = [*head["paths"][0]["steps"], *candidate["steps"]]
                    for index, step in enumerate(steps, 1):
                        step["sequence"] = index
                    digest = hashlib.sha256(json.dumps(steps, sort_keys=True).encode()).hexdigest()[:24]
                    paths.append({"path_id": digest, "steps": steps})
                    if len(paths) >= max_paths:
                        break
                if len(paths) >= max_paths:
                    break
            if paths:
                return {"status": "RESOLVED", "paths": paths, "complete": False,
                        "truncated": len(paths) >= max_paths, "path_limit_reached": len(paths) >= max_paths,
                        "source_scope": "approved_mapping_plus_explicit_Ecore_edges",
                        "effective_bounds": {"max_depth": max_depth, "max_paths": max_paths}}
            return result
        if start.startswith(PROCESS_PREFIX) and end.startswith(PROCESS_PREFIX):
            graph = await self.f.call("mdr", "get_business_process_hierarchy", {
                "business_process_id": start, "direction": direction,
                "depth": max_depth, "limit": 500})
            adjacency: dict[str, list[tuple[str, dict[str, Any], str]]] = {}
            for edge in graph.get("edges", []):
                if edge.get("assertion_status") != "SOURCE_DOCUMENTED":
                    continue
                if direction in ("both", "out"):
                    adjacency.setdefault(edge["source_id"], []).append((edge["target_id"], edge, "outbound"))
                if direction in ("both", "in"):
                    adjacency.setdefault(edge["target_id"], []).append((edge["source_id"], edge, "inbound"))
            for choices in adjacency.values():
                choices.sort(key=lambda value: (value[0], value[1]["edge_id"]))
            queue = deque([(start, [], frozenset({start}))])
            paths = []
            while queue and len(paths) < max_paths:
                current, steps, visited = queue.popleft()
                if current == end:
                    digest = hashlib.sha256(json.dumps(steps, sort_keys=True).encode()).hexdigest()[:24]
                    paths.append({"path_id": digest, "steps": steps})
                    continue
                if len(steps) >= max_depth:
                    continue
                for neighbor, edge, travel in adjacency.get(current, []):
                    if neighbor in visited:
                        continue
                    step = {"sequence": len(steps) + 1, "source_id": current,
                            "target_id": neighbor, "reference": edge["predicate"],
                            "direction": travel, "assertion_type": edge["assertion_status"],
                            "evidence_source": "mdr", "evidence": edge["evidence"],
                            "edge_id": edge["edge_id"], "raw_arrow": edge.get("raw_arrow"),
                            "raw_stereotype": edge.get("raw_stereotype")}
                    queue.append((neighbor, [*steps, step], visited | {neighbor}))
            limit_reached = bool(queue) and len(paths) >= max_paths
            truncated = bool(graph.get("truncated") or limit_reached)
            return {"status": "RESOLVED" if paths else "SEARCH_LIMIT_REACHED" if truncated or max_depth < 5
                    else "INSUFFICIENT_EVIDENCE", "paths": paths,
                    "complete": bool(paths) and graph.get("complete", False) and not truncated,
                    "truncated": truncated, "path_limit_reached": limit_reached,
                    "snapshot_id": graph.get("snapshot_id"),
                    "effective_bounds": {"max_depth": max_depth, "max_paths": max_paths},
                    "reason": "Only explicit source-local edges are definitive"}
        return {"status": "INSUFFICIENT_EVIDENCE", "paths": [], "complete": False,
                "reason": "No verified process path joins these identifiers"}
