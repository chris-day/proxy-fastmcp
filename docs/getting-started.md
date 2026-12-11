# Getting started

Create the local environment with Python 3.14.4:

```sh
/usr/bin/python3.14 -m venv .venv
.venv/bin/python -m pip install -c constraints.txt -e '.[test,docs]'
cp config.example.toml config.toml
```

Start the MDR server on port 8446 and the Ecore server on port 8443 using their
own HTTPS configurations. The Ecore model may take several minutes to load.
Check that both services are ready, then start the proxy:

```sh
scripts/run-server.ksh --config config.toml --check
scripts/run-server.ksh --config config.toml
```

Configure an MCP client with
`https://starlord.perdl.com:8448/mcp`. The client should verify the HTTPS
certificate. The `--check` command validates configuration and lists MCP tools
from each upstream without starting the listener.
