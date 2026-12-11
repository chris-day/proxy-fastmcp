"""Namespaced FastMCP proxy and direct HTTPS entry point."""

import argparse
import asyncio
import logging
import sys
import threading
import time
from collections.abc import Callable

from fastmcp import Client, FastMCP
from fastmcp.server import create_proxy
import uvicorn

from .config import Config, load_config


logger = logging.getLogger(__name__)


class StartupProgress:
    """Report startup phases and repeat the current phase during slow work."""

    def __init__(self, heartbeat_seconds: float = 15.0) -> None:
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
        while not self.stopped.wait(self.heartbeat_seconds):
            with self.lock:
                print(
                    f"[startup +{time.monotonic() - self.started:.0f}s] Still working: {self.phase}",
                    file=sys.stderr,
                    flush=True,
                )


def build_mcp(config: Config) -> FastMCP:
    """Mount both remote MCP servers under stable namespaces."""
    mcp = FastMCP("MDR and Ecore Proxy")
    for name, url in config.upstreams.items():
        mcp.mount(create_proxy(url, provider_error_strategy="raise"), namespace=name)
    return mcp


async def check_upstreams(
    config: Config, timeout: float = 15.0, progress: Callable[[str], None] | None = None
) -> None:
    """Fail startup when either configured upstream cannot list MCP tools."""

    async def probe(name: str, url: str) -> None:
        try:
            async with asyncio.timeout(timeout):
                async with Client(url) as client:
                    await client.list_tools()
        except Exception as exc:
            raise RuntimeError(f"{name} upstream is unavailable at {url}: {exc}") from exc
        message = f"{name} upstream ready: {url}"
        if progress is not None:
            progress(message)
        else:
            logger.info(message)

    await asyncio.gather(*(probe(name, url) for name, url in config.upstreams.items()))


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the MDR and Ecore MCP proxy over HTTPS")
    parser.add_argument("--config", default="config.toml", help="TOML configuration file")
    parser.add_argument("--check", action="store_true", help="validate config and list upstream tools, then exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        with StartupProgress() as progress:
            progress.report(f"Reading configuration {args.config}")
            config = load_config(args.config)
            progress.report("Checking MDR and Ecore HTTPS upstreams")
            asyncio.run(check_upstreams(config, progress=progress.report))
            if args.check:
                progress.report("Both upstreams are ready")
                return 0
            progress.report("Mounting MDR and Ecore MCP proxies")
            mcp = build_mcp(config)
            app = mcp.http_app(path=config.mcp_path)
            progress.report(f"Starting HTTPS listener on {config.host}:{config.port}{config.mcp_path}")
        uvicorn.run(
            app,
            host=config.host,
            port=config.port,
            ssl_certfile=str(config.certfile),
            ssl_keyfile=str(config.keyfile),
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
