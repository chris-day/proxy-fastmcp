# MCP behavior

The proxy mounts the MDR server in the `mdr` namespace and Ecore in `ecore`.
MCP tools include `mdr_search_mdr`, `mdr_read_mdr`, `ecore_search`, and
`ecore_fetch`. The original Ecore names `search`, `fetch`, `describe_type`,
`search_elements`, and `get_neighborhood` remain available. `search` now
returns evidence from both sources, and `fetch` accepts its Ecore and MDR IDs.
Ecore's `ecore://schema` resource is
published through the namespace as `ecore://ecore/schema`. The proxy forwards
MCP tool calls and resource reads to the respective upstream; it does not
load the MDR documents or Ecore model itself.

MDR's `reindex_mdrs` tool is also available as `mdr_reindex_mdrs`. This tool
changes the upstream index. The initial proxy has the same unauthenticated
access model as the current upstream deployments, so restrict network access
if that tool should not be public.

MDR citations use the upstream's `/mdr/...` pages on port 8446. Ecore evidence
links use `/evidence/...` on port 8443. These are ordinary HTTP routes, not MCP
resources, and the proxy does not serve them on port 8448. Returned absolute
links continue to open against the upstream servers.

See the [versioned tool contract](federated-mcp/contracts/v1.0.0.md) for
partial-result behavior, ID lifecycle, health semantics and semantic limits.
