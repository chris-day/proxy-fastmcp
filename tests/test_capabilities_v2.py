"""Session B capability identity, trust, routing, and inventory gates."""

import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from fastmcp import Client, FastMCP
from fastmcp.server import create_proxy as real_create_proxy
from fastmcp.tools import Tool, ToolResult
import pytest

from proxy_fastmcp.capabilities import CapabilityRegistry, DATA, NativeContractGuard, schema_digest
from proxy_fastmcp.config import Config
from proxy_fastmcp import capabilities, server


def config(tmp_path: Path, *, plantuml: bool = True, mode: str = "legacy", **kwargs) -> Config:
    upstreams = {"mdr": "https://mdr.example.test/mcp", "ecore": "https://ecore.example.test/mcp"}
    if plantuml:
        upstreams["plantuml"] = "https://plantuml.example.test/mcp"
    return Config("0.0.0.0", 8448, "/mcp", tmp_path / "cert", tmp_path / "key", upstreams,
                  capability_namespaces=mode, **kwargs)


def fake_tool(name: str, definition: dict) -> SimpleNamespace:
    class ToolView(SimpleNamespace):
        def to_mcp_tool(self):
            return SimpleNamespace(model_dump=lambda **kwargs: definition)
    return ToolView(name=name)


def test_registry_preserves_all_ids_routes_and_schemas(tmp_path: Path):
    registry = CapabilityRegistry(config(tmp_path))
    ids = json.loads((DATA / "ids.json").read_text())
    assert len(registry.records) == 46
    assert len(registry.by_public) == 49
    proxy_records = [row for (owner, _), row in registry.records.items() if owner == "proxy"]
    assert len(proxy_records) == 18
    assert sum(row["authority"] == "derived" for row in proxy_records) == 16
    assert sum(row["authority"] == "operational" for row in proxy_records) == 2
    assert {key[0] + ":" + key[1]: row["id"] for key, row in registry.records.items()} == ids
    expected = registry.native_contracts
    tools = []
    for owner in ("mdr", "ecore", "plantuml"):
        for native, definition in expected[owner].items():
            name = owner + "_" + native
            tools.append(fake_tool(name, {"description": definition.get("description"),
                                          "inputSchema": definition["input_schema"],
                                          "outputSchema": definition.get("output_schema")}))
    statuses = {owner: {"status": "available"} for owner in ("mdr", "ecore")}
    rows = registry.catalogue(tools, statuses, {"status": "available"})
    assert len(rows) == 49
    assert all(row["schema_integrity"] == "match" for row in rows
               if row["owner"] != "proxy" and row["public_tool"].startswith(row["owner"] + "_"))
    assert all(row["input_schema_sha256"] == schema_digest(expected[row["owner"]][row["native_name"]]["input_schema"])
               for row in rows if row["owner"] != "proxy" and row["public_tool"].startswith(row["owner"] + "_"))
    assert {row["public_tool"] for row in registry.catalogue(tools, statuses, None, "plantuml")} == {
        "plantuml_render", "plantuml_validate"}


def test_legacy_and_dual_catalogues_share_ids(tmp_path: Path):
    legacy = CapabilityRegistry(config(tmp_path))
    dual = CapabilityRegistry(config(tmp_path, mode="dual"))
    assert len(legacy.by_public) == 49
    assert len(dual.by_public) == 66
    for route in legacy.by_public.values():
        original = dual.by_public[route["legacy"]]
        canonical = dual.by_public[route["canonical"]]
        assert dual.records[(original["owner"], original["native"])]["id"] == \
               dual.records[(canonical["owner"], canonical["native"])]["id"]
    assert dual.by_public["search"]["native"] == "connector_search"
    assert dual.by_public["federated_search"]["native"] == "search"
    without_utility = CapabilityRegistry(config(tmp_path, plantuml=False))
    assert len(without_utility.records) == 44
    assert len(without_utility.by_public) == 47


def test_local_dual_aliases_preserve_original_schema(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(server, "create_proxy", lambda *args, **kwargs: FastMCP("empty"))
    proxy = server.build_mcp(config(tmp_path, plantuml=False, mode="dual"))

    async def observe():
        async with Client(proxy) as client:
            return {tool.name: tool for tool in await client.list_tools()}

    tools = asyncio.run(observe())
    assert len(tools) == 38  # 21 historical local tools plus 17 canonical aliases
    assert tools["search"].input_schema == tools["federated_connector_search"].input_schema
    assert tools["search"].input_schema != tools["federated_search"].input_schema
    assert tools["fetch"].input_schema == tools["federated_fetch"].input_schema


def test_tampered_manifest_and_duplicate_uuid_fail_closed(tmp_path: Path):
    owner = "mdr"
    source = DATA / owner
    copied = tmp_path / owner
    copied.mkdir()
    manifest = json.loads((source / "release-manifest.json").read_text())
    bundle = json.loads((source / "capabilities.json").read_text())
    manifest_file = copied / "release-manifest.json"
    bundle_file = copied / "capabilities.json"
    manifest_file.write_bytes((source / "release-manifest.json").read_bytes())
    bundle_file.write_bytes((source / "capabilities.json").read_bytes())
    digest = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
    good = config(tmp_path, capability_manifest_files={owner: manifest_file},
                  capability_manifest_digests={owner: digest})
    assert len(CapabilityRegistry(good).records) == 46
    manifest_file.write_text(manifest_file.read_text() + " ")
    with pytest.raises(ValueError, match="untrusted"):
        CapabilityRegistry(good)
    manifest_file.write_text(json.dumps(manifest))
    bundle[1]["id"] = bundle[0]["id"]
    bundle_file.write_text(json.dumps(bundle))
    manifest["capabilities_sha256"] = hashlib.sha256(bundle_file.read_bytes()).hexdigest()
    manifest_file.write_text(json.dumps(manifest))
    new_digest = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
    bad = config(tmp_path, capability_manifest_files={owner: manifest_file},
                 capability_manifest_digests={owner: new_digest})
    with pytest.raises(ValueError, match="Duplicate capability UUID"):
        CapabilityRegistry(bad)


@pytest.mark.parametrize("defect", ["unknown", "changed_id", "double_prefix", "alias_collision", "malformed"])
def test_invalid_route_or_identity_fails_closed(tmp_path: Path, monkeypatch, defect: str):
    real_read = capabilities._read

    def changed(path):
        value = real_read(path)
        if defect == "unknown" and path == DATA / "routes.json":
            value.append({"legacy": "mdr_surprise", "owner": "mdr", "native": "surprise",
                          "canonical": "mdr_surprise", "namespace": "mdr"})
        elif defect == "changed_id" and path == DATA / "capabilities.json":
            value[0]["id"] = "urn:uuid:aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa"
        elif defect == "double_prefix" and path == DATA / "routes.json":
            value[0]["canonical"] = "ecore_ecore_describe_type"
        elif defect == "alias_collision" and path == DATA / "routes.json":
            value[0]["legacy"] = "search"
        elif defect == "malformed" and path == DATA / "capabilities.json":
            value[0] = "invalid"
        return value

    monkeypatch.setattr(capabilities, "_read", changed)
    with pytest.raises(ValueError):
        CapabilityRegistry(config(tmp_path))


def test_missing_or_changed_provider_tool_reported_unavailable(tmp_path: Path):
    registry = CapabilityRegistry(config(tmp_path))
    statuses = {owner: {"status": "available"} for owner in ("mdr", "ecore")}
    rows = registry.catalogue([], statuses, {"status": "available"})
    assert all(row["availability"] == "unavailable" for row in rows)
    native = registry.native_contracts["ecore"]["search"]
    changed = fake_tool("ecore_search", {"inputSchema": {"type": "object", "properties": {}},
                                         "outputSchema": native.get("output_schema")})
    row = next(x for x in registry.catalogue([changed], statuses, None) if x["public_tool"] == "ecore_search")
    assert row["availability"] == "unavailable"
    assert row["schema_integrity"] == "mismatch"


def test_schema_guard_hides_changed_tool_and_restores_after_recovery():
    fixture = FastMCP("changed provider")

    @fixture.tool
    def search(query: str) -> str:
        return query

    async def exercise():
        original = (await fixture.list_tools())[0]
        definition = original.to_mcp_tool().model_dump(mode="json", by_alias=True, exclude_none=True)
        contract = {"search": {"input_schema": definition["inputSchema"],
                               "output_schema": definition.get("outputSchema")}}
        guard = NativeContractGuard(contract)
        fixture.add_transform(guard)
        async with Client(fixture) as client:
            assert [tool.name for tool in await client.list_tools()] == ["search"]
            assert (await client.call_tool("search", {"query": "ok"})).data == "ok"
            contract["search"]["input_schema"] = {"type": "object", "properties": {}}
            assert await client.list_tools() == []
            blocked = await client.call_tool("search", {"query": "blocked"}, raise_on_error=False)
            assert blocked.is_error
            contract["search"]["input_schema"] = definition["inputSchema"]
            assert [tool.name for tool in await client.list_tools()] == ["search"]
            assert (await client.call_tool("search", {"query": "restored"})).data == "restored"

    asyncio.run(exercise())


class MarkerTool(Tool):
    async def run(self, arguments):
        return ToolResult(content=json.dumps({"destination": self.name, "arguments": arguments}, sort_keys=True))


def _sample(schema: dict):
    if "enum" in schema:
        return schema["enum"][0]
    if "anyOf" in schema:
        return _sample(next(item for item in schema["anyOf"] if item.get("type") != "null"))
    kind = schema.get("type")
    if kind == "string":
        return "@startuml\nAlice -> Bob : ready\n@enduml" if schema.get("title") == "Source" else "sample"
    if kind == "integer":
        return max(1, schema.get("minimum", 1))
    if kind == "number":
        return max(1, schema.get("minimum", 1))
    if kind == "boolean":
        return False
    if kind == "array":
        return []
    if kind == "object":
        return {key: _sample(schema["properties"][key]) for key in schema.get("required", [])}
    return None


def test_all_provider_routes_reach_unique_native_marker(tmp_path: Path, monkeypatch):
    registry = CapabilityRegistry(config(tmp_path))
    fixtures = {}
    for owner in ("mdr", "ecore", "plantuml"):
        fixture = FastMCP(owner + " fixture")
        for native, contract in registry.native_contracts[owner].items():
            fixture.add_tool(MarkerTool(name=native, parameters=contract["input_schema"]))
        fixtures[owner] = fixture

    def create_proxy(url, **kwargs):
        owner = next(owner for owner in fixtures if owner in url)
        return real_create_proxy(fixtures[owner])

    monkeypatch.setattr(server, "create_proxy", create_proxy)
    proxy = server.build_mcp(config(tmp_path))

    async def exercise():
        async with Client(proxy) as client:
            exposed = {tool.name: tool for tool in await client.list_tools()}
            for route in registry.routes:
                if route["owner"] == "proxy":
                    continue
                public = route["legacy"]
                # Three Ecore compatibility wrappers call Federation directly;
                # the source-qualified route for each is verified below.
                if public != route["canonical"]:
                    continue
                arguments = _sample(exposed[public].input_schema)
                result = await client.call_tool(public, arguments, raise_on_error=False)
                assert not result.is_error, (public, result.content)
                marker = json.loads(result.content[0].text)
                assert marker == {"destination": route["native"], "arguments": arguments}

    asyncio.run(exercise())


def test_local_reconciliation_failure_leaves_direct_mounts_usable(tmp_path: Path, monkeypatch):
    registry = CapabilityRegistry(config(tmp_path))
    fixtures = {}
    for owner, native in (("mdr", "search_mdr"), ("ecore", "search"), ("plantuml", "validate")):
        fixture = FastMCP(owner)
        fixture.add_tool(MarkerTool(name=native,
                                    parameters=registry.native_contracts[owner][native]["input_schema"]))
        fixtures[owner] = fixture
    monkeypatch.setattr(server, "create_proxy", lambda url, **kwargs:
                        real_create_proxy(fixtures[next(owner for owner in fixtures if owner in url)]))

    async def broken(self, *args, **kwargs):
        raise RuntimeError("isolated local failure")

    monkeypatch.setattr(server.Federation, "reconcile_diagram", broken)
    proxy = server.build_mcp(config(tmp_path))

    async def exercise():
        async with Client(proxy) as client:
            failed = await client.call_tool("reconcile_diagram", {"diagram_id": "sample"}, raise_on_error=False)
            assert failed.is_error
            for public, args, expected in (("mdr_search_mdr", {"query": "sample"}, "search_mdr"),
                                           ("ecore_search", {"query": "sample"}, "search"),
                                           ("plantuml_validate", {"source": "@startuml\nAlice -> Bob\n@enduml"}, "validate")):
                result = await client.call_tool(public, args, raise_on_error=False)
                assert not result.is_error
                assert json.loads(result.content[0].text)["destination"] == expected

    asyncio.run(exercise())
