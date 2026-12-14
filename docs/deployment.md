# Deployment

The proxy terminates TLS directly in Uvicorn on port 8448. It uses the same
certificate bundle and key paths shown in the MDR and Ecore HTTPS examples.
The server account needs read access to those files and network access to
the upstream services on ports 8446 and 8443. Ensure the hostname in each
upstream URL matches its certificate.

Start the two upstream services before the proxy where possible. At startup,
the proxy queries both over HTTPS and reports their status. The listener can
start with one or both upstreams unavailable; `health_check` then reports
degraded or unavailable status. The `--check` command exits with an error if
either upstream is unavailable. There is no automatic restart of an upstream.
Run a single proxy process initially.

```sh
scripts/run-server.ksh --config config.toml
```

With both upstreams running, verify discovery and calls through port 8448:

```sh
.venv/bin/python scripts/smoke.py
```

The launcher changes to the project root and replaces itself with the virtual
environment's Python process, so Ctrl-C reaches the server directly. Startup
messages show elapsed time for configuration, upstream discovery, and mounting.
During a long startup phase, a heartbeat repeats the current phase every
15 seconds by default. Set `server.startup_heartbeat_seconds` to a positive
number of seconds or `"never"` to disable it. Press Ctrl-C to stop: during startup the process exits with status
130 and no traceback; after listening starts, Uvicorn handles graceful
shutdown. To validate without listening, use `--check`.
The static documentation site has a separate hostname and builds with:

```sh
.venv/bin/zensical build --clean
```

The generated files go to `site/`. `docs/CNAME` identifies
`proxy-fastmcp.perdl.com` for GitHub Pages hosting.
