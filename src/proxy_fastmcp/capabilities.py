"""Pinned, validated capability metadata and deterministic public routing."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jsonschema
import rfc8785
from fastmcp.server.transforms import Transform

from .config import Config


DATA = Path(__file__).with_name("capability_data")
PROVIDERS = ("mdr", "ecore", "plantuml")
PROCESS_NATIVE = {"list_business_processes", "search_business_processes", "get_business_process",
                  "get_business_process_hierarchy", "get_business_process_activities",
                  "get_business_process_transactions", "get_business_process_inventory_summary"}
PROCESS_PUBLIC = {"resolve_business_process", "reconcile_business_process",
                  "get_business_process_coverage", "get_business_process_trace"}
PINNED_MANIFESTS = {
    "mdr": "9eaefc2ebb39999f01cf67881f39443c47b848738781075035b0bbaf6cdc1389",
    "ecore": "63a2124061e3b1821bb937d498fdd8c40f1dd2798481a75e30983c02197ad32a",
    "plantuml": "a086720738b6aa96902006a139d7d08debb565b07fdea45422866ceabba01d5d",
}


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def schema_digest(schema: dict[str, Any] | None) -> str | None:
    return hashlib.sha256(rfc8785.dumps(schema)).hexdigest() if schema is not None else None


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class NativeContractGuard(Transform):
    """Hide changed provider tools from both discovery and invocation."""

    def __init__(self, contracts: dict[str, dict]) -> None:
        self.contracts = contracts

    def _approved(self, tool: Any) -> bool:
        expected = self.contracts.get(tool.name)
        if expected is None:
            return False
        actual = tool.to_mcp_tool().model_dump(mode="json", by_alias=True, exclude_none=True)
        return (actual.get("inputSchema") == expected.get("input_schema") and
                actual.get("outputSchema") == expected.get("output_schema"))

    async def list_tools(self, tools):
        return [tool for tool in tools if self._approved(tool)]

    async def get_tool(self, name, call_next, *, version=None):
        tool = await call_next(name, version=version)
        return tool if tool is not None and self._approved(tool) else None


class CapabilityRegistry:
    """Load one immutable snapshot; reject tampered or conflicting bundles."""

    def __init__(self, config: Config) -> None:
        schema = _read(DATA / "capability.schema.json")
        validator = jsonschema.Draft202012Validator(schema)
        self.routes = _read(DATA / "routes.json")
        self.expected_ids = _read(DATA / "ids.json")
        self.native_contracts = _read(DATA / "native-contracts.json")
        records = _read(DATA / "capabilities.json")
        self.provider_manifests: dict[str, dict] = {}
        for owner in PROVIDERS:
            # An unconfigured utility has no public route or metadata requirement.
            if owner == "plantuml" and owner not in config.upstreams:
                continue
            manifest_file = (config.capability_manifest_files or {}).get(
                owner, DATA / owner / "release-manifest.json")
            expected = (config.capability_manifest_digests or {}).get(owner, PINNED_MANIFESTS[owner])
            if not manifest_file.is_file() or file_digest(manifest_file) != expected:
                raise ValueError(f"{owner} capability release manifest is missing or untrusted")
            manifest = _read(manifest_file)
            if manifest.get("owner") != owner or manifest.get("contract_version", manifest.get("manifest_version")) != "2.0.0":
                raise ValueError(f"{owner} capability release manifest is invalid")
            capability_file = manifest_file.with_name("capabilities.json")
            if (not capability_file.is_file() or
                    file_digest(capability_file) != manifest.get("capabilities_sha256")):
                raise ValueError(f"{owner} capability bundle digest mismatch")
            provider_records = _read(capability_file)
            if not isinstance(provider_records, list) or len(provider_records) != manifest.get("capability_count", len(manifest.get("operations", []))):
                raise ValueError(f"{owner} capability bundle count mismatch")
            records.extend(provider_records)
            self.provider_manifests[owner] = manifest

        if not isinstance(records, list) or any(not isinstance(x, dict) for x in records):
            raise ValueError("Malformed capability records")
        if len(records) != len({x.get("id") for x in records}):
            raise ValueError("Duplicate capability UUID")
        keys: dict[tuple[str, str], dict] = {}
        for row in records:
            validator.validate(row)
            key = (row["owner"], row["native"])
            if key in keys:
                raise ValueError(f"Duplicate capability owner/native: {key}")
            if self.expected_ids.get(row["owner"] + ":" + row["native"]) != row["id"]:
                raise ValueError(f"Capability UUID changed: {key}")
            keys[key] = row
        route_keys = {(x["owner"], x["native"]) for x in self.routes
                      if x["owner"] != "plantuml" or "plantuml" in config.upstreams}
        if set(keys) != route_keys:
            raise ValueError("Capability records and routes disagree")
        public = set()
        canonical = set()
        for route in self.routes:
            if route["owner"] == "plantuml" and "plantuml" not in config.upstreams:
                continue
            if route["legacy"] in public or route["canonical"] != route["namespace"] + "_" + route["native"]:
                raise ValueError("Duplicate or malformed capability route")
            public.add(route["legacy"])
            canonical.add(route["canonical"])
        if any(x in canonical and x != next(r["canonical"] for r in self.routes if r["legacy"] == x)
               for x in public & canonical):
            raise ValueError("Capability alias shadows another operation")
        self.records = keys
        self.by_public = {route["legacy"]: route for route in self.routes
                          if route["owner"] != "plantuml" or "plantuml" in config.upstreams}
        if config.capability_namespaces == "dual":
            for route in self.routes:
                if route["owner"] == "plantuml" and "plantuml" not in config.upstreams:
                    continue
                self.by_public.setdefault(route["canonical"], route)
        self.config = config

    def allowed_native(self, owner: str) -> set[str]:
        return {native for (source, native), row in self.records.items()
                if source == owner and row["exposure"] == "public"}

    def local_aliases(self) -> dict[str, str]:
        """Return canonical local names that need extra tool registrations."""
        if self.config.capability_namespaces != "dual":
            return {}
        return {route["canonical"]: route["legacy"] for route in self.routes
                if route["owner"] == "proxy" and route["canonical"] != route["legacy"]}

    def catalogue(self, tools: list[Any], statuses: dict[str, dict], utility: dict | None,
                  source_id: str | None = None) -> list[dict]:
        observed = datetime.now(timezone.utc).isoformat()
        listed = {tool.name: tool for tool in tools}
        output = []
        for public, route in self.by_public.items():
            record = self.records[(route["owner"], route["native"])]
            namespace = route["namespace"]
            if source_id is not None and source_id != namespace:
                continue
            tool = listed.get(public)
            if route["owner"] in ("mdr", "ecore"):
                availability = statuses[route["owner"]]["status"] if tool else "unavailable"
            elif route["owner"] == "plantuml":
                availability = (utility or {}).get("status", "unavailable") if tool else "unavailable"
            elif namespace == "proxy":
                availability = "available" if tool else "unavailable"
            else:
                available = sum(statuses[source]["status"] == "available" for source in ("mdr", "ecore"))
                availability = ("available" if available == 2 else "degraded" if available else "unavailable") if tool else "unavailable"
                if route["legacy"] in PROCESS_PUBLIC and not {"mdr_" + name for name in PROCESS_NATIVE} <= listed.keys():
                    availability = "unavailable"
            definition = tool.to_mcp_tool().model_dump(mode="json", by_alias=True, exclude_none=True) if tool else {}
            contract = self.native_contracts.get(route["owner"], {}).get(route["native"])
            is_adapter = route["owner"] == "ecore" and public != route["canonical"]
            schema_matches = (is_adapter or contract is None or tool is None or
                              (definition.get("inputSchema") == contract.get("input_schema") and
                               definition.get("outputSchema") == contract.get("output_schema")))
            if not schema_matches:
                availability = "unavailable"
            canonical_name = route["canonical"]
            aliases = [name for name, candidate in self.by_public.items()
                       if candidate["canonical"] == canonical_name and name != public]
            output.append({
                "public_tool": public, "source_id": namespace,
                "description": definition.get("description", ""),
                "upstream_tool": route["native"] if route["owner"] != "proxy" else None,
                "availability": availability, "compatibility_aliases": aliases,
                "capability_id": record["id"], "owner": route["owner"],
                "authority": record["authority"], "native_name": route["native"],
                "canonical_name": canonical_name, "public_name": public,
                "alias_of": canonical_name if public != canonical_name else None,
                "dependencies": record["dependencies"], "contract_version": record["version"],
                "input_schema_sha256": schema_digest(definition.get("inputSchema")),
                "output_schema_sha256": schema_digest(definition.get("outputSchema")),
                "observed_at": observed if tool else None,
                "stale": tool is None and route["owner"] != "proxy",
                "schema_integrity": "not_applicable" if contract is None else
                                    "adapter" if is_adapter and tool else
                                    "match" if schema_matches and tool else "mismatch" if tool else "not_observed",
                "native_input_schema_sha256": schema_digest(contract.get("input_schema")) if contract else None,
                "native_output_schema_sha256": schema_digest(contract.get("output_schema")) if contract else None,
            })
        return output
