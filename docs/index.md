# proxy-fastmcp

`proxy-fastmcp` presents the MDR and Ecore FastMCP servers through one HTTPS
Streamable HTTP MCP endpoint:

```text
https://starlord.perdl.com:8448/mcp
```

The proxy listens on `0.0.0.0:8448`. Its upstream connections use HTTPS and
normal certificate verification. The upstream servers continue to own their
data and citation pages.

Use [Getting started](getting-started.md) to install and run the service.
The [Federated MCP guide](federated-mcp/README.md) covers legacy tool
compatibility, source-aware search and fetch, health, provenance and limits.
