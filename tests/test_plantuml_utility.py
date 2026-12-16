"""PlantUML is a filtered utility, not a third evidence authority."""
import asyncio
import base64
from pathlib import Path

from fastmcp import Client, FastMCP
from fastmcp.tools import ToolResult
from fastmcp.server import create_proxy as real_create_proxy
from mcp.types import ImageContent

from proxy_fastmcp.config import Config
from proxy_fastmcp import server


def test_plantuml_mount_filters_and_forwards(monkeypatch, tmp_path: Path):
    def create_proxy(url, **kwargs):
        fixture = FastMCP("fixture")

        @fixture.tool
        def validate(source: str) -> dict:
            return {"valid": source != "invalid", "source_sha256": "fixed"}

        @fixture.tool
        def render(source: str, format: str = "png") -> ToolResult:
            if source == "invalid":
                return ToolResult(content="SYNTAX_ERROR", is_error=True)
            blocks = [ImageContent(type="image", mimeType="image/png", data=base64.b64encode(b"png").decode()),
                      ImageContent(type="image", mimeType="image/svg+xml", data=base64.b64encode(b"svg").decode())]
            return ToolResult(content=blocks, structured_content={"images": [{"format": "png"}, {"format": "svg"}]})

        @fixture.tool
        def surprise() -> str:
            return "hidden"

        @fixture.resource("test://secret")
        def secret() -> str:
            return "hidden"
        return real_create_proxy(fixture)

    monkeypatch.setattr(server, "create_proxy", create_proxy)
    config = Config(host="0.0.0.0", port=8448, mcp_path="/mcp",
                    certfile=tmp_path / "cert", keyfile=tmp_path / "key",
                    upstreams={"mdr": "https://mdr.test/mcp", "ecore": "https://ecore.test/mcp",
                               "plantuml": "https://plantuml.test/mcp"})

    async def exercise():
        proxy = server.build_mcp(config)
        async with Client(proxy) as client:
            names = {tool.name for tool in await client.list_tools()}
            assert {"plantuml_validate", "plantuml_render"} <= names
            assert not any(name.startswith("plantuml_") and name not in
                           {"plantuml_validate", "plantuml_render"} for name in names)
            assert not any("plantuml" in str(resource.uri) for resource in await client.list_resources())
            result = await client.call_tool("plantuml_render", {"source": "fixed", "format": "both"})
            assert [part.type for part in result.content] == ["image", "image"]
            assert [base64.b64decode(part.data) for part in result.content] == [b"png", b"svg"]
            assert result.structured_content["images"] == [{"format": "png"}, {"format": "svg"}]
            invalid = await client.call_tool("plantuml_render", {"source": "invalid"}, raise_on_error=False)
            assert invalid.is_error and not any(part.type == "image" for part in invalid.content)

    asyncio.run(exercise())
