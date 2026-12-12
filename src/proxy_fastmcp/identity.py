"""Trusted, deployment-independent aliases for Ecore graph objects."""

import base64
import binascii
import json
from pathlib import Path


PREFIX = "ecore:object:v1:"


def _encode(value: dict[str, str]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode(value: str) -> dict[str, str]:
    if not value.startswith(PREFIX) or len(value) > 4096:
        raise ValueError("Invalid logical Ecore object ID")
    try:
        part = value[len(PREFIX):]
        record = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (ValueError, UnicodeError, binascii.Error) as exc:
        raise ValueError("Invalid logical Ecore object ID") from exc
    if (not isinstance(record, dict) or set(record) != {"resource", "revision", "fragment"}
            or not all(isinstance(v, str) and v for v in record.values())):
        raise ValueError("Invalid logical Ecore object ID")
    return record


class EcoreIdentity:
    """Map configured physical resources to release-scoped public identities."""

    def __init__(self, path: Path | None = None) -> None:
        self.by_physical: dict[tuple[str, str], str] = {}
        self.by_logical: dict[tuple[str, str], str] = {}
        if path is None:
            return
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("version") != "1.0.0" or not isinstance(data.get("resources"), list):
            raise ValueError("Invalid Ecore resource mapping version")
        for row in data["resources"]:
            physical, logical, revision = (row.get(key) for key in
                                           ("physical_uri", "logical_resource_id", "source_revision"))
            if (not all(isinstance(v, str) and v for v in (physical, logical, revision))
                    or "#" in physical or not logical.startswith("ecore:resource:v1:")):
                raise ValueError("Invalid Ecore resource mapping entry")
            pkey, lkey = (physical, revision), (logical, revision)
            if pkey in self.by_physical or lkey in self.by_logical:
                raise ValueError("Duplicate Ecore resource mapping")
            self.by_physical[pkey] = logical
            self.by_logical[lkey] = physical

    def public_id(self, graph_id: str, revision: str) -> str | None:
        physical, marker, fragment = graph_id.partition("#")
        logical = self.by_physical.get((physical, revision))
        if not marker or not fragment or logical is None:
            return None
        return PREFIX + _encode({"resource": logical, "revision": revision,
                                 "fragment": fragment})

    def upstream_id(self, identifier: str) -> str:
        record = _decode(identifier)
        physical = self.by_logical.get((record["resource"], record["revision"]))
        if physical is None:
            raise ValueError("Logical Ecore resource is not configured for this release")
        return physical + "#" + record["fragment"]

    @staticmethod
    def is_logical(identifier: str) -> bool:
        return identifier.startswith(PREFIX)
