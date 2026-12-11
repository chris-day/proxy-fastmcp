# FastMCP proxy implementation plan

This is the initial implementation plan. The federated extension and its
degraded-operation behavior are documented in `docs/federated-mcp/`.

## Goal and initial topology

Provide one Streamable HTTP MCP endpoint at
`https://starlord.perdl.com:8448/mcp` for the two existing servers:

| Namespace | Upstream MCP endpoint | Current configuration |
| --- | --- | --- |
| `mdr` | `https://starlord.perdl.com:8446/mcp` | `../mdr-fastmcp/config.example.toml` |
| `ecore` | `https://starlord.perdl.com:8443/mcp` | `../ecore-fastmcp/iso20022-https.toml` |

The proxy will connect to the already running upstream HTTPS services. It will
not import either server's application code or load their data in its process.
Mount each upstream with `fastmcp.server.create_proxy(url)` on a parent
`FastMCP` instance, using the namespaces above. This yields names such as
`mdr_search_mdr` and `ecore_search`, and keeps future name collisions out of
the shared tool catalog. Keep resources and prompts available through the same
mounts; confirm the exact namespaced URI in the integration test.

## 1. Python project and environment

1. Add `pyproject.toml` with `requires-python = ">=3.14.4,<3.15"`, a
   `proxy-fastmcp` console entry point, `fastmcp>=4.2.6,<5`,
   `uvicorn[standard]>=0.30`, a `docs` extra containing `zensical>=0.1.6`,
   and a `test` extra containing `pytest` and `httpx`. Record resolved versions
   in a lock file or constraints file so deployment is reproducible.
2. Create the repository-local virtual environment with the installed
   `/usr/bin/python3.14` (verified as Python 3.14.4):

   ```sh
   /usr/bin/python3.14 -m venv .venv
   .venv/bin/python -m pip install -c constraints.txt -e '.[test,docs]'
   .venv/bin/python --version
   ```

3. Keep `.venv/`, generated site output, local config, and secrets out of Git.
   Add a short setup section to `README.md`.

## 2. Configuration and startup

Add `config.example.toml` and a small loader that validates the bind address,
port, MCP path, upstream HTTPS URLs, and readable certificate/key files. Allow
an explicit `--config` path; keep the checked-in example free of secrets.
The initial values should be:

```toml
[server]
host = "0.0.0.0"
port = 8448
mcp_path = "/mcp"

[server.tls]
certfile = "/var/abinitio/abinitio-app-hub/config/ssl/nginx-bundle.crt"
keyfile = "/var/abinitio/abinitio-app-hub/config/ssl/perdl-nopassphrase.key"

[upstreams]
mdr = "https://starlord.perdl.com:8446/mcp"
ecore = "https://starlord.perdl.com:8443/mcp"
```

Use `FastMCP("MDR and Ecore Proxy")`, mount each `create_proxy(url)` under its
namespace, build the ASGI app with `mcp.http_app(path="/mcp")`, and serve it
with `uvicorn.run(..., ssl_certfile=..., ssl_keyfile=...)`. This follows the MDR
server's direct Uvicorn pattern; the Ecore server also passes these TLS fields
to Uvicorn through FastMCP. Preserve normal HTTPS certificate verification for
upstream connections and use a hostname covered by the upstream certificate.
Start with one Uvicorn process through an executable
`scripts/run-server.ksh --config config.toml` launcher. It should change to
the repository root and `exec` the virtual environment's Python module, as
the Ecore server does. Report elapsed startup phases and a 15-second heartbeat
during upstream checks. Catch Ctrl-C during startup without a traceback; once
the listener starts, let Uvicorn finish graceful shutdown.

FastMCP proxy connections are lazy: starting the listener does not prove that
either upstream is available. Add an explicit startup or readiness check that
connects to each upstream and reports failure clearly. Decide whether an
unavailable upstream should prevent startup; the initial deployment should
fail readiness until both configured services answer, while keeping failures
visible in logs during later outages.

## 3. Documentation kit

Add `zensical.toml` with `site_url = "https://proxy-fastmcp.perdl.com"`,
`docs_dir = "docs"`, `site_dir = "site"`, and navigation for getting started,
configuration, deployment, and MCP behavior. Add `docs/CNAME` containing
`proxy-fastmcp.perdl.com` if the site is hosted through GitHub Pages.
Document the Python 3.14.4 setup, HTTPS certificate paths and permissions,
port 8448, both upstream URLs, tool namespaces, startup dependencies,
troubleshooting, and the docs build command:

```sh
.venv/bin/zensical build --clean
```

The documentation hostname is the static site address. The MCP endpoint uses
`starlord.perdl.com:8448` under the current server certificate and network
configuration. A later DNS/certificate change can give the MCP endpoint its
own hostname without changing `site_url`.

## 4. Verification and completion criteria

1. Test configuration validation, including malformed upstream URLs and
   missing TLS files. Test composition against small in-process or local HTTP
   fixture servers to verify namespacing, tool calls, resources, and failure
   reporting without loading the full ISO model.
2. With both existing servers running, connect a FastMCP client to
   `https://starlord.perdl.com:8448/mcp` and confirm that the catalog includes
   `mdr_search_mdr` and `ecore_search`, one tool from each upstream can be
   called, and the Ecore resource can be read. Check TLS verification rather
   than disabling it.
3. Confirm the proxy serves HTTPS on port 8448, closes cleanly, and reports an
   unavailable upstream clearly. Run the test suite and
   `.venv/bin/zensical build --clean` successfully.

The upstream servers also serve HTTP citation/evidence routes outside MCP:
MDR under `/mdr/...` and Ecore under `/evidence/...`. Mounting MCP proxies does
not relay those routes. Their existing absolute citation URLs should continue
to point directly at ports 8446 and 8443; verify that returned links remain
reachable. Include forwarding those pages through the proxy only if a later
requirement calls for one public origin.

## References

- [FastMCP server composition](https://gofastmcp.com/docs/servers/composition)
- [FastMCP proxy provider and connection behavior](https://gofastmcp.com/docs/servers/providers/proxy)
- Existing HTTPS examples: `../mdr-fastmcp/config.example.toml` and
  `../ecore-fastmcp/iso20022-https.toml`
