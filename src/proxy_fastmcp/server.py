"""Namespaced FastMCP proxy and direct HTTPS entry point."""

import argparse
import asyncio
from copy import deepcopy
import logging
import sys
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server import create_proxy
import uvicorn
from pydantic import Field

from .config import Config, load_config
from .federation import AUTHORITY, FETCH_SCHEMA, SEARCH_SCHEMA, SOURCES, Federation


logger = logging.getLogger(__name__)
PROCESS_NATIVE = {"list_business_processes", "search_business_processes", "get_business_process",
                  "get_business_process_hierarchy", "get_business_process_activities",
                  "get_business_process_transactions", "get_business_process_inventory_summary"}
PROCESS_PUBLIC = {"resolve_business_process", "reconcile_business_process",
                  "get_business_process_coverage", "get_business_process_trace"}
PLANTUML_TOOLS = {"validate", "render"}
PLANTUML_PROBE = "@startuml\nAlice -> Bob : ready\n@enduml"


def uvicorn_log_config(service_name: str) -> dict:
    """Prefix Uvicorn startup, error, and access lines with the service name."""
    config = deepcopy(uvicorn.config.LOGGING_CONFIG)
    for formatter in config["formatters"].values():
        formatter["fmt"] = f"{service_name}:{formatter['fmt']}"
    return config


class StartupProgress:
    """Report startup phases and repeat the current phase during slow work."""

    def __init__(self, heartbeat_seconds: float | None = 15.0) -> None:
        self.started = time.monotonic()
        self.heartbeat_seconds = heartbeat_seconds
        self.phase = "starting"
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._heartbeat, daemon=True)

    def __enter__(self) -> "StartupProgress":
        self.thread.start()
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.stopped.set()
        self.thread.join()

    def report(self, message: str) -> None:
        with self.lock:
            self.phase = message
            print(f"[startup +{time.monotonic() - self.started:.0f}s] {message}", file=sys.stderr, flush=True)

    def _heartbeat(self) -> None:
        if self.heartbeat_seconds is None:
            return
        while not self.stopped.wait(self.heartbeat_seconds):
            with self.lock:
                print(
                    f"[startup +{time.monotonic() - self.started:.0f}s] Still working: {self.phase}",
                    file=sys.stderr,
                    flush=True,
                )


def build_mcp(config: Config) -> FastMCP:
    """Expose legacy Ecore names, federated tools, and source-qualified tools."""
    mcp = FastMCP("ISO 20022 Federated MCP")
    federation = Federation(config)
    for name, url in config.upstreams.items():
        upstream = create_proxy(url, provider_error_strategy="warn")
        if name == "plantuml":
            upstream.enable(names=PLANTUML_TOOLS, components={"tool"}, only=True)
        mcp.mount(upstream, namespace=name)
    # The gateway has no per-tool administrator authentication. Index mutation
    # belongs on the MDR server's operator interface, not its public proxy.
    mcp.disable(names={"mdr_reindex_mdrs", "mdr_import_validation", "mdr_generate_mappings"}, components={"tool"})

    read_only = {"readOnlyHint": True}

    @mcp.tool(annotations=read_only, output_schema=SEARCH_SCHEMA)
    async def search(query: str) -> dict:
        """Find citable ISO 20022 model and MDR evidence; IDs work with fetch."""
        outcome = await federation.search(query)
        return {"results": [{key: item[key] for key in ("id", "title", "url")}
                            for item in outcome.results],
                "partial": outcome.partial, "source_status": outcome.sources}

    @mcp.tool(annotations=read_only, output_schema=FETCH_SCHEMA)
    async def fetch(id: str) -> dict:
        """Fetch legacy Ecore evidence or a source-qualified MDR section."""
        try:
            return await federation.fetch(id)
        except ValueError as exc:
            raise ToolError(str(exc)) from None

    @mcp.tool(annotations=read_only)
    async def describe_type(type_id: str) -> dict:
        """Describe an Ecore class by name or schema ID; absent classes return found=false and suggestions."""
        return await federation.call("ecore", "describe_type", {"type_id": type_id})

    @mcp.tool(annotations=read_only)
    async def search_elements(query: str, type_id: str | None = None, limit: int = 20) -> dict:
        """Find model objects by ID, name, or keywords; type_id accepts a class name or schema ID."""
        return await federation.call("ecore", "search_elements", {"query": query, "type_id": type_id, "limit": limit})

    @mcp.tool(annotations=read_only)
    async def get_neighborhood(element_id: str, direction: Literal["both", "out", "in"] = "both",
                               reference_types: list[str] | None = None,
                               depth: Annotated[int, Field(ge=0, le=5)] = 1,
                               limit: Annotated[int, Field(ge=1, le=500)] = 100) -> dict:
        """Traverse links by graph, evidence, or unique XMI ID; invalid requests return found=false."""
        return await federation.call("ecore", "get_neighborhood", {
            "element_id": element_id, "direction": direction, "reference_types": reference_types,
            "depth": depth, "limit": limit,
        })

    @mcp.tool(annotations=read_only)
    async def federated_search(query: str, sources: list[str] | None = None, limit: int = 20) -> dict:
        """Search selected sources with provenance and explicit partial-result status."""
        outcome = await federation.search(query, sources=sources, limit=limit)
        return {"results": outcome.results, "partial": outcome.partial, "source_status": outcome.sources}

    @mcp.tool(annotations=read_only)
    async def list_sources() -> dict:
        """List authoritative sources, current availability, and upstream capabilities."""
        statuses = await federation.source_statuses()
        populations = (await federation.coverage())["sources"]
        observed_at = datetime.now(timezone.utc).isoformat()
        return {"sources": [{"source_id": source, "name": AUTHORITY[source][0],
                             "authority_scope": AUTHORITY[source][1],
                             "status": statuses[source]["status"],
                             "source_revision": populations[source].get("source_revision"),
                             "capabilities": statuses[source]["tool_names"],
                             "protocol_version": statuses[source].get("protocol_version"),
                             "observed_at": observed_at}
                            for source in SOURCES]}

    @mcp.tool(annotations=read_only)
    async def list_capabilities(source_id: str | None = None) -> dict:
        """List the public MCP capabilities actually advertised by this proxy."""
        allowed = (*SOURCES, "federated", "proxy", "plantuml") if "plantuml" in config.upstreams else (*SOURCES, "federated", "proxy")
        if source_id is not None and source_id not in allowed:
            raise ValueError("source_id must be ecore, mdr, federated, proxy, or configured plantuml")
        listed = await mcp.list_tools()
        statuses = await federation.source_statuses()
        available = sum(value["status"] == "available" for value in statuses.values())
        process_ready = PROCESS_NATIVE <= set(statuses["mdr"].get("tool_names", []))
        utility = await probe_plantuml(config) if "plantuml" in config.upstreams else None
        capabilities = []
        for tool in listed:
            name = tool.name
            owner = ("plantuml" if name.startswith("plantuml_") else
                     "mdr" if name.startswith("mdr_") else
                     "ecore" if name.startswith("ecore_") or name in
                     {"describe_type", "search_elements", "get_neighborhood"} else
                     "federated" if name in {"search", "fetch", "federated_search", "resolve_identifier",
                                             "get_provenance", "get_trace_path", "get_coverage",
                                             "get_related_evidence", "resolve_diagram_elements",
                                             "reconcile_diagram", "get_diagram_provenance",
                                             "resolve_business_process", "reconcile_business_process",
                                             "get_business_process_coverage", "get_business_process_trace"} else "proxy")
            if source_id is None or source_id == owner:
                capabilities.append({"public_tool": name, "source_id": owner,
                                     "description": tool.description or "",
                                     "upstream_tool": name.removeprefix(f"{owner}_") if owner in (*SOURCES, "plantuml") else None,
                                     "availability": "unavailable" if name in PROCESS_PUBLIC and not process_ready else
                                     utility["status"] if owner == "plantuml" and utility else
                                     statuses[owner]["status"] if owner in SOURCES else
                                     ("available" if available == 2 else "degraded" if available else "unavailable")
                                     if owner == "federated" else "available",
                                     "compatibility_aliases": [name.removeprefix("ecore_")]
                                     if name in {"ecore_describe_type", "ecore_search_elements",
                                                 "ecore_get_neighborhood"} else []})
        return {"capabilities": capabilities}

    @mcp.tool(annotations=read_only)
    async def health_check() -> dict:
        """Report independent source and proxy status without masking outages."""
        statuses = await federation.source_statuses()
        for source, tool in (("ecore", "describe_type"), ("mdr", "list_mdrs")):
            if statuses[source]["status"] == "available":
                try:
                    await federation.call(source, tool,
                                          {"type_id": "BusinessTransaction"} if source == "ecore" else {})
                    statuses[source]["invocation"] = "healthy"
                except Exception as exc:
                    statuses[source]["status"] = "degraded"
                    statuses[source]["invocation"] = type(exc).__name__
            else:
                statuses[source]["invocation"] = "not_checked"
        available = sum(value["status"] == "available" for value in statuses.values())
        names = {tool.name for tool in await mcp.list_tools()}
        process_missing = sorted({"mdr_" + name for name in PROCESS_NATIVE} - names)
        required = {"search", "fetch", "describe_type", "search_elements", "get_neighborhood",
                    "list_sources", "list_capabilities", "health_check", "federated_search",
                    "get_provenance", "resolve_identifier", "get_trace_path", "get_coverage",
                    "get_related_evidence", "resolve_diagram_elements", "reconcile_diagram",
                    "get_diagram_provenance", "resolve_business_process",
                    "reconcile_business_process", "get_business_process_coverage",
                    "get_business_process_trace"}
        utility = await probe_plantuml(config) if "plantuml" in config.upstreams else None
        result = {"status": "healthy" if available == 2 and required <= names and not process_missing else
                "degraded" if available else "unavailable",
                "proxy_liveness": "healthy", "proxy_readiness": "healthy" if available == 2 and not process_missing else
                "degraded" if available else "unavailable",
                "sources": statuses,
                "discovery_integrity": {source: statuses[source]["status"] for source in SOURCES},
                "tool_registration": {"status": "healthy" if required <= names else "degraded",
                                      "missing": sorted(required - names)},
                "process_contract": {"status": "healthy" if not process_missing else "unavailable",
                                     "missing": process_missing},
                "routing_integrity": {"status": "not_checked",
                                      "reason": "Use regression calls to verify individual public routes"},
                "federated_search": {"status": "healthy" if available == 2 else
                                     "degraded" if available else "unavailable"}}
        if utility is not None:
            result["utilities"] = {"plantuml": utility}
        return result

    @mcp.tool(annotations=read_only)
    async def get_provenance(id: str) -> dict:
        """Return source provenance for an evidence identifier."""
        try:
            record = await federation.fetch(id)
        except ValueError as exc:
            raise ToolError(str(exc)) from None
        return {"id": record["id"], "found": record.get("found", True),
                "metadata": record.get("metadata", {}), "url": record.get("url")}

    @mcp.tool(annotations=read_only)
    async def resolve_identifier(identifier: str, sources: list[str] | None = None) -> dict:
        """Resolve verified source identifiers without asserting cross-source equivalence."""
        return await federation.resolve_identifier(identifier, sources)

    @mcp.tool(annotations=read_only)
    async def get_trace_path(start_identifier: str, end_identifier: str,
                             direction: Literal["both", "out", "in"] = "both",
                             max_depth: Annotated[int, Field(ge=0, le=5)] = 5,
                             max_paths: Annotated[int, Field(ge=1, le=20)] = 20,
                             reference_types: list[str] | None = None) -> dict:
        """Find bounded typed Ecore paths or reviewed, release-compatible direct cross-source mappings."""
        return await federation.trace_path(start_identifier, end_identifier, direction,
                                           max_depth, max_paths, reference_types)

    @mcp.tool(annotations=read_only)
    async def get_coverage() -> dict:
        """Report Ecore population, MDR diagram inventory and assessed mapping coverage separately."""
        return await federation.coverage()

    @mcp.tool(annotations=read_only)
    async def get_related_evidence(identifier: str, target_release: str | None = None) -> dict:
        """Return reviewed cross-source relations and separate unapproved candidates."""
        return await federation.related_evidence(identifier, target_release)

    @mcp.tool(annotations=read_only)
    async def resolve_diagram_elements(diagram_id: str, diagram_revision: str | None = None,
                                       sources: list[str] | None = None,
                                       target_release: str | None = None) -> dict:
        """Reconcile native MDR parsed elements with reviewed Ecore mappings; unresolved labels stay candidates."""
        return await federation.diagram_elements(diagram_id, diagram_revision, sources, target_release)

    @mcp.tool(annotations=read_only)
    async def reconcile_diagram(diagram_id: str, diagram_revision: str | None = None,
                                target_release: str | None = None,
                                include_trace: bool = False) -> dict:
        """Compose native MDR narrative findings and separately governed cross-source assertions."""
        return await federation.reconcile_diagram(diagram_id, diagram_revision, target_release, include_trace)

    @mcp.tool(annotations=read_only)
    async def get_diagram_provenance(diagram_id: str, diagram_revision: str | None = None,
                                     include_mappings: bool = True) -> dict:
        """Combine native MDR diagram lineage with proxy mapping lineage without changing source provenance."""
        return await federation.diagram_provenance(diagram_id, diagram_revision, include_mappings)

    @mcp.tool(annotations=read_only)
    async def resolve_business_process(business_process_id: str, process_revision: str | None = None,
                                       max_candidates: Annotated[int, Field(ge=1, le=50)] = 20,
                                       include_evidence: bool = True) -> dict:
        """Find verified Ecore BusinessProcess review candidates for one MDR occurrence; labels never assert identity."""
        return await federation.process.resolve(business_process_id, process_revision,
                                                max_candidates, include_evidence)

    @mcp.tool(annotations=read_only)
    async def reconcile_business_process(business_process_id: str, process_revision: str | None = None,
                                         include_trace: bool = False) -> dict:
        """Keep documentary process findings distinct from governed Ecore correspondence and candidates."""
        return await federation.process.reconcile(business_process_id, process_revision, include_trace)

    @mcp.tool(annotations=read_only)
    async def get_business_process_coverage() -> dict:
        """Count native MDR process occurrences, Ecore BusinessProcess instances and assessed mappings separately."""
        return await federation.process.coverage()

    @mcp.tool(annotations=read_only)
    async def get_business_process_trace(start_identifier: str, end_identifier: str,
                                         direction: Literal["both", "out", "in"] = "both",
                                         max_depth: Annotated[int, Field(ge=0, le=5)] = 5,
                                         max_paths: Annotated[int, Field(ge=1, le=20)] = 20) -> dict:
        """Return bounded source-local process paths or current reviewed cross-source mapping steps."""
        return await federation.process.trace(start_identifier, end_identifier, direction, max_depth, max_paths)
    return mcp


async def check_upstreams(
    config: Config, timeout: float = 15.0, progress: Callable[[str], None] | None = None,
    strict: bool = True,
) -> dict[str, str]:
    """Observe upstream readiness; optionally reject a degraded startup."""

    async def probe(name: str, url: str) -> tuple[str, str]:
        try:
            async with asyncio.timeout(timeout):
                async with Client(url) as client:
                    listed = {tool.name for tool in await client.list_tools()}
                    if name == "plantuml":
                        if not PLANTUML_TOOLS <= listed:
                            raise RuntimeError("PlantUML tool discovery incomplete")
                        result = await client.call_tool("validate", {"source": PLANTUML_PROBE})
                        if result.is_error or not (result.structured_content or {}).get("valid"):
                            raise RuntimeError("PlantUML renderer probe failed")
        except Exception as exc:
            if strict:
                raise RuntimeError(f"{name} upstream is unavailable at {url}: {exc}") from exc
            message = f"{name} upstream unavailable ({type(exc).__name__}); continuing in degraded mode"
            if progress is not None:
                progress(message)
            else:
                logger.warning(message)
            return name, "unavailable"
        message = f"{name} upstream ready: {url}"
        if progress is not None:
            progress(message)
        else:
            logger.info(message)
        return name, "available"

    results = await asyncio.gather(*(probe(name, url) for name, url in config.upstreams.items()))
    return dict(results)


async def probe_plantuml(config: Config, timeout: float = 5.0) -> dict:
    """Keep utility readiness separate from evidence authority status."""
    if "plantuml" not in config.upstreams:
        return {"status": "not_configured"}
    try:
        async with asyncio.timeout(timeout):
            async with Client(config.upstreams["plantuml"]) as client:
                names = {tool.name for tool in await client.list_tools()}
                if not PLANTUML_TOOLS <= names:
                    return {"status": "unavailable", "reason": "tool_discovery"}
                result = await client.call_tool("validate", {"source": PLANTUML_PROBE})
                if result.is_error or not (result.structured_content or {}).get("valid"):
                    return {"status": "degraded", "reason": "renderer_probe"}
                return {"status": "available"}
    except Exception:
        return {"status": "unavailable", "reason": "connection"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the MDR and Ecore MCP proxy with optional PlantUML utility over HTTPS")
    parser.add_argument("--config", default="config.toml", help="TOML configuration file")
    parser.add_argument("--check", action="store_true", help="validate config and list upstream tools, then exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        config = load_config(args.config)
        with StartupProgress(config.startup_heartbeat_seconds) as progress:
            progress.report(f"Loaded configuration {args.config}")
            progress.report("Checking configured HTTPS upstreams")
            asyncio.run(check_upstreams(config, progress=progress.report, strict=args.check))
            if args.check:
                progress.report("All configured upstreams are ready")
                return 0
            progress.report("Mounting configured MCP upstreams")
            mcp = build_mcp(config)
            app = mcp.http_app(path=config.mcp_path)
            progress.report(f"Starting HTTPS listener on {config.host}:{config.port}{config.mcp_path}")
        uvicorn.run(
            app,
            host=config.host,
            port=config.port,
            ssl_certfile=str(config.certfile),
            ssl_keyfile=str(config.keyfile),
            log_config=uvicorn_log_config(config.service_name),
        )
    except KeyboardInterrupt:
        print("Interrupted; MCP proxy stopped.", file=sys.stderr, flush=True)
        return 130
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"proxy-fastmcp: {exc}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
