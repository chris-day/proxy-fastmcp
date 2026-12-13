"""Read-only governed cross-source mapping records."""

import json
from pathlib import Path
from typing import Any


PREDICATES = {"documents", "depicts", "references", "correspondsTo", "derivedFrom",
              "narrowerThan", "broaderThan"}
LIFECYCLES = {"PROPOSED", "REVIEWED", "APPROVED", "REJECTED", "RETIRED", "SUPERSEDED", "STALE"}
ASSERTIONS = {"EXPLICIT_MAPPING", "CANDIDATE", "INFERRED"}
RELEASES = {"COMPATIBLE", "UNRESOLVED", "INCOMPATIBLE"}


class MappingRegistry:
    def __init__(self, path: Path | None = None) -> None:
        self.version = "1.0.0"
        self.records: list[dict[str, Any]] = []
        if path is None:
            return
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("registry_version") != self.version or not isinstance(data.get("mappings"), list):
            raise ValueError("Invalid mapping registry version")
        seen: set[str] = set()
        for record in data["mappings"]:
            self._validate(record)
            if record["mapping_id"] in seen:
                raise ValueError("Duplicate mapping ID")
            seen.add(record["mapping_id"])
            self.records.append(record)
        self.records.sort(key=lambda row: row["mapping_id"])

    @staticmethod
    def _validate(record: dict[str, Any]) -> None:
        required = {"mapping_id", "source", "target", "predicate", "assertion_status",
                    "method", "release_correspondence", "evidence_refs", "mapping_revision",
                    "created_by", "reviewed_by", "lifecycle_status"}
        if not isinstance(record, dict) or not required <= record.keys():
            raise ValueError("Mapping record is missing required fields")
        if (record["predicate"] not in PREDICATES or record["assertion_status"] not in ASSERTIONS
                or record["release_correspondence"] not in RELEASES
                or record["lifecycle_status"] not in LIFECYCLES):
            raise ValueError("Mapping record has invalid governance status")
        for endpoint in (record["source"], record["target"]):
            if (not isinstance(endpoint, dict)
                    or not {"source_id", "entity_id", "entity_revision"} <= endpoint.keys()
                    or endpoint["source_id"] not in {"ecore", "mdr"}
                    or not all(isinstance(endpoint[key], str) and endpoint[key]
                               for key in ("entity_id", "entity_revision"))):
                raise ValueError("Mapping endpoint is invalid")
        if (record["source"]["source_id"] != "mdr" or record["target"]["source_id"] != "ecore"
                or any(endpoint["source_id"] == "ecore" and not endpoint["entity_id"].startswith("ecore:object:v1:")
                       or endpoint["source_id"] == "mdr" and not endpoint["entity_id"].startswith("mdr:")
                       for endpoint in (record["source"], record["target"]))):
            raise ValueError("Mapping endpoints must use cross-source logical IDs")
        for key in ("mapping_id", "method", "mapping_revision", "created_by"):
            if not isinstance(record[key], str) or not record[key]:
                raise ValueError("Mapping governance field is empty")
        if record["reviewed_by"] is not None and (
                not isinstance(record["reviewed_by"], str) or not record["reviewed_by"]):
            raise ValueError("Mapping reviewer is invalid")
        if not isinstance(record["evidence_refs"], list) or not all(
                isinstance(item, str) and item for item in record["evidence_refs"]):
            raise ValueError("Mapping evidence references are invalid")
        if record["lifecycle_status"] == "APPROVED" and (
                record["assertion_status"] != "EXPLICIT_MAPPING"
                or record["release_correspondence"] != "COMPATIBLE"
                or not record["evidence_refs"] or not record["reviewed_by"]):
            raise ValueError("Approved mapping needs explicit evidence, release compatibility and review")
        if record["source"]["entity_id"].startswith("mdr:businessprocess:v2:") and record["lifecycle_status"] == "APPROVED":
            evidence = record.get("release_evidence")
            if (not isinstance(evidence, dict)
                    or not all(isinstance(evidence.get(key), str) and evidence[key]
                               for key in ("source_release", "target_revision", "basis"))
                    or evidence["target_revision"] != record["target"]["entity_revision"]):
                raise ValueError("Approved process mapping needs documented release alignment")

    def for_entity(self, identifier: str) -> list[dict[str, Any]]:
        return [record for record in self.records if identifier in
                (record["source"]["entity_id"], record["target"]["entity_id"])]

    @staticmethod
    def usable(record: dict[str, Any], source_revision: str | None = None,
               target_revision: str | None = None) -> bool:
        return (record["lifecycle_status"] == "APPROVED"
                and record["assertion_status"] == "EXPLICIT_MAPPING"
                and record["release_correspondence"] == "COMPATIBLE"
                and (source_revision is None or record["source"]["entity_revision"] == source_revision)
                and (target_revision is None or record["target"]["entity_revision"] == target_revision))
