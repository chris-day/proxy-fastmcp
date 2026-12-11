# ChatGPT connector integration v1.0.0

**Status: CONNECTOR_VERIFICATION_REQUIRED.** The connected ISO20022 tool
inventory still showed five old names and a direct call returned a generic
internal error during this investigation. Codex could not read the connector's
configured URL or force its remote tool cache to refresh. The revised proxy
was verified through a FastMCP client against live upstreams, but it was not
published to the production listener.

After an authorised deployment:

1. Confirm the connector points to the proxy HTTPS `/mcp` URL, with a trusted
   certificate and any required authentication.
2. Run an independent MCP `tools/list` and `tools/call` against that exact URL.
   Confirm all five legacy names and the new `mdr_` and federation tools.
3. Use the connector's refresh or reconnect action, if available. If its UI
   has no refresh action, remove and re-add the connector only after recording
   its existing configuration and with owner approval.
4. In a new ChatGPT session, inspect the visible tool names and call
   `describe_type` with `BusinessTransaction`, `search` with `payment`, and
   `fetch` with the complete `id` value returned by that search. MDR IDs begin
   with `mdr:v1:`; a shortened ID or citation URL is not a fetch ID.
5. Record connector-visible names, results, errors and timing. If it still
   lists only the old names, investigate connector-side caching or publication
   separately from the proxy's MCP behavior.

FastMCP and the observed upstreams advertise `tools.list_changed=true`.
That capability does not establish that ChatGPT will refresh an existing
connector inventory automatically. No connector-side refresh behavior was
verified here.
