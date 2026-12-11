# ISO 20022 Federated MCP

The current corrective-action evidence is in [v1.1.0](diagnostics/v1.1.0.md).

Version 1.0.0. This documentation records the implementation and live checks
performed on 11 December 2026. It distinguishes verified proxy behavior from
ChatGPT connector behavior that still requires a deployed endpoint and refresh.

- [Diagnostic report](diagnostics/v1.0.0.md)
- [Architecture](architecture/v1.0.0.md)
- [Tool contract](contracts/v1.0.0.md)
- [Identity and provenance](contracts/identity-v1.0.0.md)
- [Test report](testing/v1.0.0.md)
- [Operations](operations/v1.0.0.md)
- [ChatGPT integration](operations/chatgpt-v1.0.0.md)
- [Business process evidence](examples/v1.0.0.md)
- [ADR register](adr/v1.0.0.md)
- [Release notes](release-notes-v1.0.0.md)

Machine-readable baseline artefacts are
[tool routing](tool-routing-registry.json),
[source inventory](source-registry.json),
[evidence schema](evidence-envelope.schema.json), and
[trace schema](trace-path.schema.json). The captured MCP inventories used by
tests are in `tests/fixtures/inventory/`.
