# Corrective release notes v1.1.0

Full message identifier searches now verify all four Ecore fields, so a
related version cannot appear as an exact legacy search result.
`resolve_identifier` reports related versions separately. MDR fetch metadata
now distinguishes document-wide `msg_ids` from literal section IDs and
unversioned narrative message names. The unauthenticated mutating
`mdr_reindex_mdrs` route is disabled on the public proxy; direct MDR operator
access is unchanged. The proxy advertises 23 tools.

The original MDR diagram bytes are absent from the configured Markdown source.
Ecore still exposes physical source paths through its existing model contract.
No cross-source release mapping has been asserted. The production proxy was
not deployed or restarted during this work. Readiness is
**PARTIALLY_OPERATIONAL** for v1.1.0 because P1 source assets and logical
identities, baseline-file verification, and live ChatGPT invocation remain
open. The P0 server-side version and metadata-scope corrections were verified
against live upstreams through an in-memory proxy.

To roll back locally, restore the previous proxy code revision and restart
the listener using the existing `config-proxy.toml`. The upstream repositories,
MDR index and source documents were not modified. If reverting the proxy,
clients again see document-wide MDR IDs without a scope marker and full-ID
search can rank a different version first.
