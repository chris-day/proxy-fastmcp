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
## Capability manifests (v2.0.0)

The proxy ships a reviewed local copy of the MDR, Ecore, and optional PlantUML
capability bundles. Their release manifests are pinned by SHA-256. Startup
rejects a missing, changed, or inconsistent bundle. `list_capabilities` includes
the immutable capability UUID, owner, authority, native and canonical names,
contract version, availability, observation time, and RFC 8785 schema hashes.
Missing approved upstream tools remain in that catalogue as unavailable.

The historical 49 names remain the default. To advertise canonical aliases as
well, set:

```toml
[capabilities]
namespaces = "dual"
```

This publishes 66 names with all three providers configured. Test the client
tool limit and refresh behavior before enabling it in a deployed configuration.
To pin a separately reviewed provider bundle, use its release manifest and
exact file digest:

```toml
[capabilities.manifests.mdr]
file = "releases/mdr/release-manifest.json"
sha256 = "<SHA-256 of release-manifest.json>"
```

The manifest and its adjacent `capabilities.json` must agree on owner, metadata
version, count, and digest. The proxy also checks UUIDs against its frozen ID
map. These bundled provider manifests are integration candidates; MDR and Ecore
exported them from dirty worktrees, and the running upstream Git revisions are
not exposed over MCP. Obtain clean release attestations before production
approval. The gateway keeps federation in process and still uses only MDR,
Ecore, and optional PlantUML upstream endpoints.
