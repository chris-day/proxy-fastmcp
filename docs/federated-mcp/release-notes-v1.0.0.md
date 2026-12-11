# Release notes v1.0.0

The proxy now advertises and routes the original five Ecore names while
retaining the source-qualified Ecore and MDR mounts. It adds federated
search/fetch, source and capability discovery, health reporting, provenance,
bounded Ecore trace paths, and evidence-based source population counts.
Unavailable sources are isolated; both-unavailable search raises an error.

Compatibility checks found equal input schemas, output schemas and read-only
annotations on the original five names. The documented MDR ID scheme is
reversible and checked against source revision, path and section ID at fetch.
The ID may become stale after MDR reindexing. No authoritative Ecore or MDR
content was modified.

**Release readiness: CONNECTOR_VERIFICATION_REQUIRED.** Live FastMCP calls
against both upstreams passed, but the revised proxy was not deployed to the
production listener and the connected ChatGPT tool cache was not refreshed.
Cross-source semantic mappings, full choreography reconstruction, production
authentication propagation, and complete mapping coverage are not claimed.
