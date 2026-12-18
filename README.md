# proxy-fastmcp

One HTTPS Streamable HTTP MCP endpoint for the existing MDR and Ecore FastMCP
servers. The proxy listens on `0.0.0.0:8448` and clients connect to
`https://starlord.perdl.com:8448/mcp` after deployment. It preserves the
original five Ecore tool names, exposes source-qualified `mdr_` and `ecore_`
tools, and adds evidence-preserving federated search and fetch.

## Set up

```sh
/usr/bin/python3.14 -m venv .venv
.venv/bin/python -m pip install -c constraints.txt -e '.[test,docs]'
cp config.example.toml config.toml
```

Python 3.14.4 is required. Review `config.toml` for the certificate/key paths
and upstream URLs. Start both upstreams first; the Ecore model can take several
minutes to load. Then run:

```sh
scripts/run-server.ksh --config config.toml --check
scripts/run-server.ksh --config config.toml
```

The `--check` command requires both upstreams to list MCP tools with trusted
HTTPS certificates. Normal startup continues in degraded mode if one is
unavailable, and `health_check` reports its status. The
launcher reports elapsed startup phases to standard error and repeats the
current phase every 15 seconds during a long check. Press Ctrl-C to stop;
Uvicorn finishes active shutdown after the listener has started.

## Checks and documentation

```sh
.venv/bin/pytest
.venv/bin/zensical build --clean
.venv/bin/python scripts/smoke.py
```

See the [documentation](docs/index.md) for configuration, deployment, tool
names, and citation behavior. The [federation guide](docs/federated-mcp/README.md)
records the verified contracts, limitations, and connector refresh procedure.
The static documentation site is
`https://proxy-fastmcp.perdl.com`.

Optional PlantUML rendering is configured as a separate utility upstream; see [PlantUML utility](docs/federated-mcp/plantuml-utility.md).

## Optional systemd integration

Use `Type=notify` and `NotifyAccess=main` with the foreground server command.
Allow enough `TimeoutStartSec` for a cold start. Startup phases appear in
`systemctl --user status mcp-proxy.service`. Readiness follows ASGI startup
and listener binding. Shutdown reports draining before Uvicorn closes
connections. A bounded check refreshes dependency status every minute. Changes are logged without restarting the process.
Use `journalctl --user -u mcp-proxy.service -f` for logs.
Without `NOTIFY_SOCKET` the normal standalone launch path is unchanged.
