# Configuration

Copy `config.example.toml` to the ignored `config.toml`. The initial values
are:

```toml
[server]
service_name = "proxy-fastmcp"
startup_heartbeat_seconds = 15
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

`server.host` must be an IP address. `server.port` must be 1–65535 and
`server.mcp_path` must start with `/` and have no trailing slash. Certificate
and key paths must exist and be readable by the service account. Relative
paths are resolved from the configuration file's directory. Keep the private
key readable only by the service account. Upstream entries must be HTTPS MCP
URLs without URL credentials, query strings, or fragments.

`server.service_name` prefixes Uvicorn startup, error, and access logs. For
example, `proxy-fastmcp:INFO:     Started server process [101900]`. It defaults
to `proxy-fastmcp` when omitted and accepts 1–64 letters, digits, dots,
underscores, or hyphens.

`server.startup_heartbeat_seconds` controls how often the current startup
phase is repeated while upstream discovery or mounting takes time. It defaults
to 15 seconds. Set a positive number of seconds, or `"never"` to disable
heartbeat reminders. Startup phase changes are still reported.

The bind address `0.0.0.0` accepts connections on every IPv4 interface. The
public client URL uses the hostname covered by the configured TLS certificate.
