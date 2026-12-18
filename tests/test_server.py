import asyncio
import logging
from pathlib import Path
import socket
import sys
import time

from fastmcp import Client, FastMCP
import pytest
import uvicorn

from proxy_fastmcp.config import Config
from proxy_fastmcp import server as proxy_server


def test_uvicorn_startup_log_includes_configured_service_name() -> None:
    settings = proxy_server.uvicorn_log_config("iso20022-proxy")
    formatter = uvicorn.logging.DefaultFormatter(
        fmt=settings["formatters"]["default"]["fmt"], use_colors=False
    )
    record = logging.LogRecord("uvicorn.error", logging.INFO, "", 0,
                               "Started server process [101900]", (), None)
    assert formatter.format(record) == "iso20022-proxy:INFO:     Started server process [101900]"
    assert settings["formatters"]["access"]["fmt"].startswith("iso20022-proxy:")
    assert uvicorn.config.LOGGING_CONFIG["formatters"]["default"]["fmt"] == "%(levelprefix)s %(message)s"


def test_health_check_reports_configured_plantuml_utility(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(proxy_server, "create_proxy", lambda *args, **kwargs: FastMCP("empty upstream"))

    async def source_statuses(self):
        return {name: {"status": "unavailable", "tool_names": []} for name in ("mdr", "ecore")}

    async def probe_plantuml(config):
        return {"status": "degraded", "reason": "renderer_probe"}

    monkeypatch.setattr(proxy_server.Federation, "source_statuses", source_statuses)
    monkeypatch.setattr(proxy_server, "probe_plantuml", probe_plantuml)
    config = Config(
        host="0.0.0.0", port=8448, mcp_path="/mcp",
        certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
        upstreams={"mdr": "https://mdr.test/mcp", "ecore": "https://ecore.test/mcp",
                   "plantuml": "https://plantuml.test/mcp"},
    )

    async def exercise():
        async with Client(proxy_server.build_mcp(config)) as client:
            result = await client.call_tool("health_check", {})
            assert result.structured_content["utilities"]["plantuml"] == {
                "status": "degraded", "reason": "renderer_probe"}

    asyncio.run(asyncio.wait_for(exercise(), 10))


async def serve_fixture(mcp: FastMCP) -> tuple[uvicorn.Server, asyncio.Task, str]:
    """Serve a fixture with the same HTTP transport as a real upstream."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(mcp.http_app(path="/mcp"), log_level="error"))
    task = asyncio.create_task(server.serve(sockets=[listener]))
    while not server.started:
        if task.done():
            await task
        await asyncio.sleep(0.01)
    return server, task, f"http://127.0.0.1:{port}/mcp"


def test_namespaced_tools_and_resource(tmp_path: Path) -> None:
    mdr = FastMCP("MDR fixture")
    ecore = FastMCP("Ecore fixture")

    @mdr.tool
    def search_mdr(query: str) -> str:
        return f"mdr:{query}"

    @mdr.tool
    def reindex_mdrs() -> dict:
        return {"updated": 1}

    @ecore.tool
    def search(query: str) -> str:
        return f"ecore:{query}"

    @ecore.resource("ecore://schema")
    def schema() -> str:
        return "fixture schema"

    async def exercise() -> None:
        servers = []
        try:
            mdr_server, mdr_task, mdr_url = await serve_fixture(mdr)
            servers.append((mdr_server, mdr_task))
            ecore_server, ecore_task, ecore_url = await serve_fixture(ecore)
            servers.append((ecore_server, ecore_task))
            config = Config(
                host="0.0.0.0", port=8448, mcp_path="/mcp",
                certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
                upstreams={"mdr": mdr_url, "ecore": ecore_url},
            )
            await proxy_server.check_upstreams(config)
            proxy = proxy_server.build_mcp(config)
            async with Client(proxy) as client:
                names = {tool.name for tool in await client.list_tools()}
                assert {"mdr_search_mdr", "ecore_search"} <= names
                assert "mdr_reindex_mdrs" not in names
                with pytest.raises(Exception, match="Unknown tool"):
                    await client.call_tool("mdr_reindex_mdrs", {})
                assert (await client.call_tool("mdr_search_mdr", {"query": "one"})).data == "mdr:one"
                assert (await client.call_tool("ecore_search", {"query": "two"})).data == "ecore:two"
                resources = await client.list_resources()
                assert "ecore://ecore/schema" in {str(resource.uri) for resource in resources}
                content = await client.read_resource("ecore://ecore/schema")
                assert "fixture schema" in str(content)
        finally:
            for server, task in servers:
                server.should_exit = True
                await task

    asyncio.run(asyncio.wait_for(exercise(), timeout=20))


def test_unavailable_upstream_fails_readiness(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    class BrokenClient:
        def __init__(self, url: str):
            self.url = url

        async def __aenter__(self):
            raise OSError("connection refused")

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(proxy_server, "Client", BrokenClient)
    config = Config(
        host="0.0.0.0", port=8448, mcp_path="/mcp",
        certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
        upstreams={"mdr": "https://mdr.example.test/mcp", "ecore": "https://ecore.example.test/mcp"},
    )
    with pytest.raises(RuntimeError, match="upstream is unavailable"):
        asyncio.run(proxy_server.check_upstreams(config))
    assert asyncio.run(proxy_server.check_upstreams(config, strict=False)) == {
        "mdr": "unavailable", "ecore": "unavailable"}


def test_legacy_tool_schemas_match_ecore_snapshot(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import json

    monkeypatch.setattr(proxy_server, "create_proxy", lambda *args, **kwargs: FastMCP("empty upstream"))
    config = Config(
        host="0.0.0.0", port=8448, mcp_path="/mcp",
        certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
        upstreams={"mdr": "https://mdr.example.test/mcp", "ecore": "https://ecore.example.test/mcp"},
    )
    proxy = proxy_server.build_mcp(config)
    async def collect():
        async with Client(proxy) as client:
            return {tool.name: tool.model_dump(mode="json", exclude_none=True) for tool in await client.list_tools()}

    actual = asyncio.run(collect())
    expected = {tool["name"]: tool for tool in json.loads(
        (Path(__file__).parent / "fixtures/inventory/ecore.json").read_text())["tools"]}
    for name, upstream in expected.items():
        assert name in actual
        for field in ("input_schema", "output_schema", "annotations"):
            if name == "get_neighborhood" and field == "input_schema":
                public = actual[name][field]
                upstream_schema = upstream[field]
                assert public["required"] == upstream_schema["required"]
                assert public["properties"]["element_id"] == upstream_schema["properties"]["element_id"]
                assert public["properties"]["direction"]["enum"] == ["both", "out", "in"]
                assert public["properties"]["depth"]["minimum"] == 0
                assert public["properties"]["depth"]["maximum"] == 5
                assert public["properties"]["limit"]["maximum"] == 500
                continue
            assert actual[name][field] == upstream[field], (name, field)


def test_capability_catalogue_matches_advertised_tools(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(proxy_server, "create_proxy", lambda *args, **kwargs: FastMCP("empty upstream"))
    async def source_statuses(self):
        return {source: {"status": "available"} for source in ("ecore", "mdr")}
    monkeypatch.setattr(proxy_server.Federation, "source_statuses", source_statuses)
    config = Config(
        host="0.0.0.0", port=8448, mcp_path="/mcp",
        certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
        upstreams={"mdr": "https://mdr.example.test/mcp", "ecore": "https://ecore.example.test/mcp"},
    )
    proxy = proxy_server.build_mcp(config)

    async def exercise():
        async with Client(proxy) as client:
            advertised = {tool.name for tool in await client.list_tools()}
            catalogue = (await client.call_tool("list_capabilities", {})).structured_content
            return advertised, {row["public_tool"]: row for row in catalogue["capabilities"]}

    advertised, listed = asyncio.run(exercise())
    assert advertised <= listed.keys()
    assert all(row["availability"] == "unavailable" for name, row in listed.items()
               if name not in advertised and row["owner"] in {"mdr", "ecore"})


def test_invalid_mdr_fetch_returns_actionable_tool_error_without_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(proxy_server, "create_proxy", lambda *args, **kwargs: FastMCP("empty upstream"))
    config = Config(
        host="0.0.0.0", port=8448, mcp_path="/mcp",
        certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
        upstreams={"mdr": "https://mdr.example.test/mcp", "ecore": "https://ecore.example.test/mcp"},
    )
    proxy = proxy_server.build_mcp(config)

    async def exercise():
        async with Client(proxy) as client:
            return [await client.call_tool(name, {"id": "mdr:v1:ig"}, raise_on_error=False)
                    for name in ("fetch", "get_provenance")]

    outcomes = asyncio.run(exercise())
    assert all(result.is_error for result in outcomes)
    assert all("use the exact id returned by search" in str(result.content) for result in outcomes)
    assert not any(record.exc_info for record in caplog.records if "Error calling tool" in record.message)


def test_startup_progress_reports_heartbeat_and_stops(capsys: pytest.CaptureFixture[str]) -> None:
    with proxy_server.StartupProgress(heartbeat_seconds=0.01) as progress:
        progress.report("Checking upstreams")
        time.sleep(0.04)
    output = capsys.readouterr().err
    assert "[startup +" in output
    assert "Checking upstreams" in output
    assert "Still working: Checking upstreams" in output
    assert not progress.thread.is_alive()


def test_startup_progress_can_disable_heartbeat(capsys: pytest.CaptureFixture[str]) -> None:
    with proxy_server.StartupProgress(heartbeat_seconds=None) as progress:
        progress.report("Checking upstreams")
        time.sleep(0.03)
    assert "Still working" not in capsys.readouterr().err
    assert not progress.thread.is_alive()


def test_main_uses_configured_startup_heartbeat(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.setattr(sys, "argv", ["proxy-fastmcp", "--config", "config.toml"])
    config = Config(
        host="0.0.0.0", port=8448, mcp_path="/mcp",
        certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
        upstreams={"mdr": "https://mdr.example.test/mcp", "ecore": "https://ecore.example.test/mcp"},
        startup_heartbeat_seconds=None,
    )
    monkeypatch.setattr(proxy_server, "load_config", lambda _: config)
    observed = []
    original_progress = proxy_server.StartupProgress

    def capture_progress(heartbeat_seconds: float | None) -> proxy_server.StartupProgress:
        observed.append(heartbeat_seconds)
        return original_progress(heartbeat_seconds)

    async def interrupted_check(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(proxy_server, "StartupProgress", capture_progress)
    monkeypatch.setattr(proxy_server, "check_upstreams", interrupted_check)
    assert proxy_server.main() == 130
    assert observed == [None]


@pytest.mark.parametrize("phase", ["startup", "serving"])
def test_control_c_exits_without_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path, phase: str
) -> None:
    monkeypatch.setattr(sys, "argv", ["proxy-fastmcp", "--config", "config.toml"])
    config = Config(
        host="0.0.0.0", port=8448, mcp_path="/mcp",
        certfile=tmp_path / "cert.pem", keyfile=tmp_path / "key.pem",
        upstreams={"mdr": "https://mdr.example.test/mcp", "ecore": "https://ecore.example.test/mcp"},
    )
    monkeypatch.setattr(proxy_server, "load_config", lambda _: config)

    async def interrupted_check(*args, **kwargs):
        raise KeyboardInterrupt

    async def ready_check(*args, **kwargs):
        return {"mdr": "available", "ecore": "available"}

    if phase == "startup":
        monkeypatch.setattr(proxy_server, "check_upstreams", interrupted_check)
    else:
        monkeypatch.setattr(proxy_server, "check_upstreams", ready_check)
        monkeypatch.setattr(proxy_server, "build_mcp", lambda _: type("FakeMCP", (), {"http_app": lambda self, path: object()})())
        monkeypatch.setattr(proxy_server.uvicorn, "run", lambda *args, **kwargs: (_ for _ in ()).throw(KeyboardInterrupt))

    assert proxy_server.main() == 130
    output = capsys.readouterr().err
    assert "Interrupted; MCP proxy stopped." in output
    assert "Traceback" not in output


def test_upstream_status_shows_degradation_and_recovery():
    results = {"ecore": "available", "mdr": "unavailable"}
    assert proxy_server.describe_upstreams(results) == "Serving MCP, 1/2 upstreams available, unavailable: mdr"
    results["mdr"] = "available"
    assert proxy_server.describe_upstreams(results) == "Serving MCP, 2/2 upstreams available"
