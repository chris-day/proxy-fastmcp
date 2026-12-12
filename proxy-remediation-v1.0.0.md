# ISO 20022 Federated MCP — Diagnostic, Remediation and Implementation Specification

**Version:** 1.0.0  
**Target environment:** Linux / Ubuntu  
**Execution environment:** Codex  
**Implementation status:** Proposed  
**Execution mode:** Autonomous implementation, validation and remediation

## 1. Objective

Investigate, diagnose, remediate and extend the existing ISO 20022 MCP proxy so that it provides a reliable, backwards-compatible, semantically integrated interface to:

1. The original ISO 20022 Ecore MCP server.
2. The newly introduced ISO 20022 MDR (Message Definition Report) MCP server.
3. Federated capabilities operating across both repositories.

The objective is not simply to expose two independent MCP servers behind a common endpoint. The longer-term objective is to establish a federated ISO 20022 knowledge access layer capable of supporting authoritative model discovery, documentary evidence retrieval, semantic traversal, business process analysis and message choreography reconstruction.

Treat the existing implementation as the authoritative starting point. Inspect it before making architectural assumptions or introducing replacement components.

## 2. Execution instructions

Proceed autonomously wherever the available evidence permits.

- Inspect the existing repositories, source code, configuration, deployment definitions and tests.
- Identify and reuse existing architectural patterns and dependencies.
- Do not unnecessarily replace working components.
- Preserve all existing functionality and uncommitted user changes. Do not reset, overwrite or discard unrelated repository content.
- Do not modify authoritative ISO 20022 Ecore models, repository resources or MDR source documents to compensate for integration defects.
- Implement changes incrementally and execute relevant tests after each significant change.
- Resolve implementation defects rather than merely documenting them.
- Record assumptions and architectural decisions.
- Ask for clarification only where an unresolved decision materially affects architecture, security, source authority or irreversible changes.
- Do not stop after producing an analysis or implementation plan. Progress through implementation, testing and documentation.
- Do not report a capability as operational without executable evidence.
- Do not deploy to production or publish externally without explicit authorisation.

Where alternative implementations exist, select the simplest maintainable solution consistent with the existing architecture and document the rationale.

## 3. Known problem statement

Following the extension of the ISO 20022 ChatGPT MCP connector to proxy both the original Ecore MCP and new MDR MCP, ChatGPT continues to discover five tools:

| Tool | Purpose |
|---|---|
| `search` | Find citable model evidence |
| `fetch` | Retrieve complete evidence records |
| `describe_type` | Describe Ecore classifiers and inherited features |
| `search_elements` | Discover model instances |
| `get_neighborhood` | Traverse directed typed references |

However, invocation of every tool fails. Representative error:

```text
INVALID_ARGUMENT
Error code: INVALID_ARGUMENT
RuntimeException: Error calling MCP tool:
Unknown tool: 'search'
```

Equivalent errors occur for all five tools. Eight separate invocations through ChatGPT failed: four searches (`MDR`, `BusinessTransaction`, `MessageDefinition`, `AccountOpening`), one classifier description, one element search, one neighbourhood request and one fetch. No new MDR-specific tools were visible.

Unverified hypotheses: upstream availability; proxy registration of both inventories; namespace prefixes; stale connector discovery; inconsistent registration and dispatch; MDR integration failure; failure at the proxy or downstream. Establish the root cause rather than assuming one.

## 4. Phase 1 — Repository and environment discovery

Inspect repository structure, Git branches/tags/working tree, architecture documentation, MCP servers and proxy, runtime and framework versions (including FastMCP where applicable), dependency lock files, configuration, environment variables, startup scripts, Docker/Compose, reverse proxy, systemd, authentication and authorisation, transports, existing tests, Ecore resources and MDR document/index locations.

```mermaid
flowchart TD
    Client[ChatGPT MCP Client] --> Proxy[ISO 20022 MCP Proxy]
    Proxy --> Ecore[Ecore MCP]
    Proxy --> MDR[MDR MCP]
    Ecore --> Model[ISO 20022 Ecore Model]
    Ecore --> Repository[ISO 20022 Repository]
    MDR --> Reports[Message Definition Reports]
```

Do not assume this logical architecture reflects the deployed topology. Produce an inventory with component, repository, runtime, version, transport, endpoint and status. Redact credentials, secrets and tokens. Establish supported MCP protocol versions and verify compatibility using installed versions and authoritative documentation.

## 5. Phase 2 — Diagnostic investigation

### 5.1 Independent upstream baselines

Connect independently to Ecore and MDR using an appropriate MCP client/test harness. For each upstream: connect; initialise; complete the initialisation lifecycle; retrieve capabilities; execute `tools/list` including pagination; inspect definitions; execute representative valid calls; verify results; capture structured errors; inspect logs.

Capture tool names, descriptions, input/output schemas, annotations, transport, server identification, protocol version, authentication requirements, evidence identifier formats and response formats. Store sanitised discovery results as regression fixtures. A successful HTTP response alone does not establish MCP conformance.

### 5.2 Proxy baseline

Repeat the tests against the proxy using its actual transport, negotiated version, headers and session handling.

```json
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe_type","arguments":{"type_id":"BusinessTransaction"}}}
```

Use the actual discovered names when testing representative calls.

### 5.3 Compare tool inventories

| Tool name | Ecore upstream | MDR upstream | Proxy advertised | Proxy executable | ChatGPT advertised |
|---|---|---|---|---|---|

Investigate name transformations, automatic prefixes, collisions, duplicate/overwritten registrations, missing aliases, routing maps, dynamic registration timing, startup sequencing, endpoint configuration, transport/session incompatibility, authentication propagation, schema incompatibility, stale connector discovery, tool-list change notifications, framework compatibility, generic exception masking, upstream failure handling and differences between local and external endpoints.

### 5.4 Establish root cause

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant P as Proxy
    participant R as Tool Registry
    participant U as Upstream MCP
    C->>P: tools/list
    P->>R: Discover registered tools
    R-->>P: Tool definitions
    P-->>C: Advertised tools
    C->>P: tools/call
    P->>R: Resolve tool name
    alt Tool resolved
        R-->>P: Upstream route
        P->>U: Forward invocation
        U-->>P: Tool result
        P-->>C: Tool result
    else Tool not resolved
        R-->>P: Unknown tool
        P-->>C: Structured error
    end
```

Locate the failure in discovery, registration, resolution, routing, invocation, response transformation or caching. Record precise source-code locations/configuration and reproducible pre-remediation evidence.

## 6. Phase 3 — Remediation and backwards compatibility

### 6.1 Restore the original Ecore tool contract

The five original tools MUST remain discoverable and callable under their original names. Preserve existing input schemas, defaults and response contracts. Verify the following observed signatures against the original implementation:

```typescript
search(args: { query: string }): Promise<{
    results: Array<{ id: string; title: string; url: string }>
}>
fetch(args: { id: string }): Promise<{
    id: string; title: string; text: string; url: string; metadata?: object
}>
describe_type(args: { type_id: string }): Promise<object>
search_elements(args: {
    query: string; type_id?: string | null; limit?: number
}): Promise<object>
get_neighborhood(args: {
    element_id: string; direction?: string; reference_types?: string[] | null;
    depth?: number; limit?: number
}): Promise<object>
```

Do not silently introduce breaking changes; use explicit compatibility adapters if unavoidable.

### 6.2 Deterministic routing

Every advertised tool MUST have an executable route. Associate public name, upstream source/name, schemas, aliases and availability. Illustrative configuration (not a requirement for YAML):

```yaml
tools:
  describe_type: {source: ecore, upstream_tool: describe_type}
  search_elements: {source: ecore, upstream_tool: search_elements}
  get_neighborhood: {source: ecore, upstream_tool: get_neighborhood}
  ecore_search: {source: ecore, upstream_tool: search}
  ecore_fetch: {source: ecore, upstream_tool: fetch}
  mdr_search: {source: mdr, upstream_tool: search}
  mdr_fetch: {source: mdr, upstream_tool: fetch}
```

Reuse framework registration and routing where equivalent. Discover actual MDR names before defining aliases.

### 6.3 Namespace collisions

Prefer `ecore_<tool_name>` and `mdr_<tool_name>` for source-qualified tools, including `ecore_search`, `ecore_fetch`, `ecore_describe_type`, `ecore_search_elements`, `ecore_get_neighborhood`, and, if supported, `mdr_search` and `mdr_fetch`.

Retain unqualified names for backwards compatibility or explicitly implemented federation. Never resolve collisions by registration order. Validate names against supported MCP and client constraints.

## 7. Phase 4 — Federated MCP architecture

```mermaid
flowchart TD
    Client[ChatGPT and Other MCP Clients] --> Gateway[Federated ISO 20022 MCP]
    Gateway --> Registry[Capability Registry]
    Gateway --> Discovery[Federated Discovery]
    Gateway --> Resolution[Identifier Resolution]
    Gateway --> Traversal[Semantic Traversal]
    Gateway --> Provenance[Provenance and Evidence]
    Registry --> EcoreAdapter[Ecore Adapter]
    Registry --> MDRAdapter[MDR Adapter]
    Discovery --> EcoreAdapter
    Discovery --> MDRAdapter
    Resolution --> EcoreAdapter
    Resolution --> MDRAdapter
    Traversal --> EcoreAdapter
    Traversal --> MDRAdapter
    Provenance --> EcoreAdapter
    Provenance --> MDRAdapter
    EcoreAdapter --> Ecore[Ecore MCP]
    MDRAdapter --> MDR[MDR MCP]
    Ecore --> Metamodel[ISO 20022 Metamodel]
    Ecore --> Repository[ISO 20022 Repository]
    MDR --> Documents[Message Definition Reports]
```

The proxy MUST NOT become a competing authoritative repository. Its responsibilities are capability discovery, routing, source coordination, identity resolution, federated retrieval, evidence normalisation, cross-source relationships, provenance, error management and traceability.

Maintain separation between authoritative model information, authoritative repository instances, authoritative MDR documentation, derived relationships, inferred relationships and user-generated interpretations.

## 8. Phase 5 — Federated tool contract

### 8.1 Capability catalogue

| Tool | Responsibility | Priority |
|---|---|---|
| `search` | Federated evidence discovery | P0 |
| `fetch` | Source-aware evidence retrieval | P0 |
| `describe_type` | Original Ecore classifier discovery | P0 |
| `search_elements` | Original Ecore instance discovery | P0 |
| `get_neighborhood` | Original Ecore traversal | P0 |
| `list_sources` | Discover upstream repositories | P0 |
| `list_capabilities` | Discover available capabilities | P0 |
| `health_check` | Assess upstream and proxy health | P0 |
| `resolve_identifier` | Resolve identifiers across sources | P1 |
| `get_provenance` | Retrieve evidence provenance | P1 |
| `get_trace_path` | Establish definitive relationship paths | P1 |
| `get_coverage` | Assess documentary and model coverage | P2 |
| `get_related_evidence` | Retrieve complementary source evidence | P2 |

P0 is mandatory for initial operational release. Implement P1/P2 where supported; return explicit unsupported/incomplete states rather than fabricating results.

### 8.2 `list_sources`

```json
{"sources":[{"source_id":"ecore","name":"ISO 20022 Ecore Repository","authority_scope":"metamodel_and_repository_instances","status":"available"},{"source_id":"mdr","name":"ISO 20022 Message Definition Reports","authority_scope":"documentary_evidence","status":"available"}]}
```

Include source identity/title, repository version, release, provenance, availability, supported capabilities and last successful health observation where known. Do not expose credentials or unnecessary infrastructure details.

### 8.3 `list_capabilities`

Optional source filter: `{"source_id":"ecore"}`. Return public name, upstream capability, ownership, description, availability, aliases and capability version. Ensure agreement with `tools/list`.

### 8.4 `health_check`

Distinguish liveness, readiness, each upstream's availability, discovery, registration, routing, invocation and federation integrity.

```json
{"status":"degraded","sources":{"ecore":{"status":"healthy"},"mdr":{"status":"unavailable"}},"tool_registration":{"status":"healthy"},"federated_search":{"status":"degraded"}}
```

A successful proxy health response MUST NOT imply both upstreams are operational.

### 8.5 Federated `search`

Preserve mandatory `query`; consider optional backwards-compatible filters:

```json
{"query":"Account Opening","sources":["ecore","mdr"],"limit":20}
```

Additional filters may include release, business area/process/transaction, message identifier, classifier, section and evidence type, but only where actually supported. Preserve the original response structure. Query applicable sources; preserve provenance and original URLs; normalise identifiers; deduplicate identical evidence without conflating distinct records describing the same concept; ensure deterministic ordering; support partial results with explicit status; retain ChatGPT citable search/fetch compatibility. If richer fields break the existing contract, use a separate `federated_search` tool.

### 8.6 Federated `fetch`

Route source-qualified evidence identifiers and preserve legacy unqualified Ecore identifiers.

```json
{
  "id":"source-qualified-evidence-id",
  "title":"Evidence title",
  "text":"Authoritative evidence content",
  "url":"https://example.org/source",
  "metadata":{"source_id":"ecore","source_record_id":"original-id","evidence_type":"model_element","source_version":"known-version","authority":"authoritative"}
}
```

Illustrative placeholders only. Preserve legacy Ecore resolution where local IDs collide; require source qualification for other ambiguous IDs; never silently return the wrong source. Every search ID must resolve through fetch for the same accessible source state.

### 8.7 `resolve_identifier`

Support classifier names, XMI IDs, EMF resource URIs/fragments, ISO message identifiers, business area/process/transaction IDs and MDR document/section IDs where available.

```json
{"identifier":"pacs.008.001.08","identifier_type":"message_definition_identifier","sources":["ecore","mdr"]}
```

Return candidates with canonical/original ID, source, version, evidence, resolution method/status and relationship assertion type. Distinguish `EXACT`, `EXPLICIT_MAPPING`, `NORMALISED`, `INFERRED`, `AMBIGUOUS`, `NOT_FOUND`, `UNAVAILABLE`. Never promote inference to exact identity.

### 8.8 `get_provenance`

Return source, release, document/section, model ID, resource URI, retrieval timestamp, assertion method, transformation, derivation evidence and mapping version where known. Consider PROV-O for RDF/JSON-LD representations without unnecessary dependencies.

### 8.9 `get_related_evidence`

```json
{"identifier":"pacs.008.001.08","sources":["ecore","mdr"],"relationship_types":["documents","describes","defines","references"]}
```

Each relationship MUST carry assertion status and evidence. Similar labels do not establish equivalence.

## 9. Phase 6 — Identity and semantic interoperability

### 9.1 Identity model

Distinguish source, resource, object, evidence, concept, version and mapping identity. They are not interchangeable.

### 9.2 XMI and EMF identity

Inspect `xmi:id`, EObjects, resource URIs, URI fragments, cross-resource references, proxy resolution, containment/non-containment, inherited features and recursion. Use persistent IDs when available. An XMI ID is not necessarily globally unique across resources or releases; qualify it with resource/release where necessary. Do not add `xmi:id` as an EAttribute to every EClass merely for traversal or substitute labels for persistent IDs.

### 9.3 ISO 20022 message identity

Inspect `MessageDefinitionIdentifier` and validate how business area, message functionality, flavour and version form a complete identifier, for example `pacs.008.001.08`. Use the actual model and values; different versions are not automatically semantically identical.

### 9.4 Evidence identifiers

Design stable, reversible or persistently resolvable source-qualified IDs: avoid collisions, preserve original IDs, support deterministic routing, release distinction, opaque IDs, safe encoding and legacy compatibility. Do not invent an externally governed URN namespace. Document syntax, escaping, lifecycle and persistence.

### 9.5 Cross-source mapping registry

Where required, maintain governed mapping records containing mapping ID, source and target IDs, relationship type, assertion status, method, source/target version, evidence references and mapping version. Distinguish explicit assertions, deterministic identifier mappings, curated mappings, lexical inference and unresolved candidates. Do not use `owl:sameAs` for uncertain or documentary relationships. Consider SSSOM where semantically appropriate.

## 10. Phase 7 — Definitive semantic trace paths

The repository is a directed typed graph, not necessarily a tree. Support recursion, multiple paths, cycles, directional and typed references, containment/non-containment, cross-resource references, cross-source mappings, depth/result limits, cycle detection and deterministic representation.

### 10.1 `get_trace_path`

```json
{"start_identifier":"source-qualified-start-id","end_identifier":"source-qualified-target-id","direction":"both","max_depth":10,"max_paths":20,"reference_types":[],"include_provenance":true}
```

```json
{"status":"resolved","paths":[{"path_id":"deterministic-path-id","steps":[{"sequence":1,"source_id":"model-object-a","reference":"actual-declaring-class.reference","direction":"outbound","target_id":"model-object-b","assertion_type":"explicit","evidence_source":"ecore"}]}]}
```

Every ordered step MUST preserve source/target identity, declaring classifier, feature or relationship identifier, direction, assertion status, authority and provenance. A path is not merely a list of labels. Distinguish `NO_PATH_FOUND`, `SEARCH_LIMIT_REACHED`, `SOURCE_UNAVAILABLE`, `UNRESOLVED_REFERENCE`, `INSUFFICIENT_EVIDENCE`. Provide completeness indicators.

## 11. Phase 8 — Business process and choreography support

Inspect actual metamodel classifiers, feature declarations, inheritance, multiplicities and population for these previously identified candidate relationships:

```text
BusinessProcess.businessProcessTrace
BusinessTransaction.transmission
MessageTransmission.send
MessageTransmission.receive
MessageTransmission.derivation
```

```mermaid
flowchart TD
    BA[Business Area] --> BP[Business Process]
    BP --> BT[Business Transaction]
    BT --> BR[Business Role]
    BR --> PA[Participant or Actor]
    BT --> MT[Message Transmission]
    MT --> MD[Message Definition]
    MD --> MC[Message Component]
    MC --> BC[Business Concept]
    MDR[MDR Documentary Evidence] -. Documentary evidence .-> BP
    MDR -. Documentary evidence .-> BT
    MDR -. Documentary evidence .-> MT
    MDR -. Documentary evidence .-> MD
```

Conceptual diagram only; edges are not verified structural features. Classify relationships as explicit Ecore, defined but unpopulated, MDR-only, deterministic identifier mappings, curated, inferred or unavailable.

### 11.1 Activity reconstruction

| Activity | Initiating role | Receiving role | Business transaction | Message | Evidence |
|---|---|---|---|---|---|

Distinguish activities from transmissions; not every activity produces a message.

### 11.2 Choreography reconstruction

Determine availability of participants, roles, senders, receivers, message definitions, transmissions, ordering, optional/conditional/alternative/repeated activities, cancellation/rejection and errors. Do not infer temporal ordering from arbitrary collection order or adjacency. Use explicit model ordering or documentary evidence; otherwise mark ordering unspecified.

### 11.3 Demonstration queries

1. Find Business Areas containing Account Opening processes or transactions.
2. Identify Investment Funds Business Processes.
3. Retrieve associated Business Transactions.
4. Retrieve participating Business Roles and Participants.
5. Retrieve Message Transmissions.
6. Resolve associated Message Definitions.
7. Retrieve corresponding MDR sections.
8. Construct an evidence-backed communication map.
9. Construct an evidence-backed activity diagram.
10. Construct an evidence-backed Mermaid sequence diagram where ordering permits.
11. Retrieve definitive paths connecting illustrated messages to source transactions.

Use representative real repository objects, not invented relationships.

## 12. Phase 9 — Coverage and integrity analysis

### 12.1 `get_coverage`

Assess business areas, processes, transactions, roles, participants, transmissions, message definitions/versions, MDR documents/sections and mappings. Report model population, documentary population, explicit mappings, deterministic mappings, inferred mappings, unmapped objects, ambiguous mappings and unassessable objects. Lack of documentation is not absence of a concept.

### 12.2 Repository integrity

Identify areas without processes; processes without transactions; transactions without roles or participants; participants/actors without relevant relationships; transmissions without send/receive or resolvable message definitions; MDR messages without repository objects and vice versa; unresolved references; cross-release inconsistencies; duplicate or ambiguous IDs.

Classify findings as `METAMODEL_VIOLATION`, `REPOSITORY_INTEGRITY_ISSUE`, `DOCUMENTATION_COVERAGE_GAP`, `MAPPING_GAP`, `OPTIONAL_FEATURE_UNPOPULATED`, `EXPECTED_ABSENCE`, `NOT_ASSESSABLE`. A missing optional relationship is not automatically a defect.

## 13. Phase 10 — Error handling and degraded operation

| Ecore | MDR | Expected behaviour |
|---|---|---|
| Available | Available | All supported capabilities operational |
| Available | Unavailable | Ecore operational; federation degraded |
| Unavailable | Available | MDR operational; federation degraded |
| Unavailable | Unavailable | Explicit unavailable status |
| Slow response | Available | Bounded Ecore timeout; MDR remains usable |
| Available | Invalid response | MDR failure isolated and reported |

Implement connection/invocation timeouts, bounded retries for safe operations, concurrency/result/traversal limits, cancellation, exception translation, structured logs and correlation IDs. Distinguish protocol errors, tool errors, unavailable sources, invalid arguments and legitimate empty results. Never convert failures into successful empty result sets. Follow negotiated MCP error semantics.

## 14. Phase 11 — Security and operations

Preserve authentication; validate arguments; enforce access controls; avoid unnecessary infrastructure disclosure and logging secrets; prevent arbitrary upstream endpoint selection and path traversal; bound recursion, document retrieval and responses; treat document/model contents as data rather than instructions; preserve external evidence provenance.

Verify actual read-only behaviour before applying MCP read-only annotations. Cache only where appropriate, distinguishing release, parameters and authorisation context. Never return incompatible cached evidence.

## 15. Phase 12 — Automated regression testing

Use the existing test framework. Separate mocked and live integration results. For each test record ID, purpose, preconditions, input, expected and actual results, pass/fail and evidence.

### 15.1 Original Ecore contract

| ID | Test |
|---|---|
| EC-001 | Original search advertised |
| EC-002 | Original fetch advertised |
| EC-003 | Original describe_type advertised |
| EC-004 | Original search_elements advertised |
| EC-005 | Original get_neighborhood advertised |
| EC-006 | All five execute |
| EC-007 | Input schemas compatible |
| EC-008 | Output contracts compatible |
| EC-009 | Legacy IDs resolve |
| EC-010 | Existing regression tests pass |

### 15.2 Proxy registration

| ID | Test |
|---|---|
| PR-001 | Both upstream inventories discoverable |
| PR-002 | Every advertised tool has executable route |
| PR-003 | Unique names |
| PR-004 | Namespaced routing |
| PR-005 | Compatibility aliases |
| PR-006 | Invalid names produce appropriate errors |
| PR-007 | Deterministic registration across restarts |
| PR-008 | Consistent startup sequencing |
| PR-009 | Discovery pagination |
| PR-010 | Advertised schemas match implementations |

### 15.3 MDR

| ID | Test |
|---|---|
| MDR-001 | Upstream initialises |
| MDR-002 | Inventory retrieved |
| MDR-003 | Tools exposed through proxy |
| MDR-004 | Representative searches execute |
| MDR-005 | Evidence records retrievable |
| MDR-006 | Document provenance preserved |
| MDR-007 | Message versions distinguishable |
| MDR-008 | MDR failure does not disable Ecore |

### 15.4 Federated discovery

| ID | Test |
|---|---|
| FED-001 | Both sources contribute |
| FED-002 | Source filters work |
| FED-003 | Search IDs resolve through fetch |
| FED-004 | Identifier collision prevention |
| FED-005 | Duplicate handling |
| FED-006 | Explicit partial results |
| FED-007 | Source authority preserved |
| FED-008 | Release preserved where available |
| FED-009 | Ambiguity reported |
| FED-010 | Exact and inferred assertions distinguished |

### 15.5 Semantic traversal

| ID | Test |
|---|---|
| SEM-001 | Classifier discovery |
| SEM-002 | Inherited features |
| SEM-003 | Typed traversal |
| SEM-004 | Correct directions |
| SEM-005 | Recursive references |
| SEM-006 | Cycle termination |
| SEM-007 | Distinct multiple paths |
| SEM-008 | Individually identifiable steps |
| SEM-009 | Cross-resource references |
| SEM-010 | Cross-source provenance |
| SEM-011 | Version-aware message identity |
| SEM-012 | No fabricated evidence |

### 15.6 Operational tests

| ID | Test |
|---|---|
| OPS-001 | Ecore failure isolated |
| OPS-002 | MDR failure isolated |
| OPS-003 | Bounded timeouts |
| OPS-004 | Recovery after restart |
| OPS-005 | Accurate degraded health |
| OPS-006 | Secrets excluded from logs |
| OPS-007 | Authentication preserved |
| OPS-008 | Consistent repeated initialisation/discovery |
| OPS-009 | Invalid arguments rejected |
| OPS-010 | Traversal/response limits enforced |

Mocked success alone MUST NOT establish that the federated integration is operational.

## 16. Phase 13 — ChatGPT connector compatibility

Verify original names remain present, callable and argument-compatible; new tools are discovered; descriptions support automatic selection; citable search and fetch work; identifiers remain stable; source URLs are meaningful; errors are intelligible. Investigate connector refresh, reconnection or republication and appropriate tool-list change notifications. Document precise client procedures. Notifications do not guarantee connector refresh. If direct testing is unavailable distinguish `PROXY_VERIFIED` from `CONNECTOR_VERIFICATION_REQUIRED`. Local tests alone do not verify end-to-end ChatGPT compatibility.

## 17. Phase 14 — Architectural decision records

| ADR | Subject |
|---|---|
| FED-ADR-001 | Federated MCP proxy architecture |
| FED-ADR-002 | Backwards-compatible tool naming |
| FED-ADR-003 | Upstream namespace and collision handling |
| FED-ADR-004 | Source-qualified evidence identifiers |
| FED-ADR-005 | Federated search and fetch contracts |
| FED-ADR-006 | Source authority and provenance |
| FED-ADR-007 | Cross-source semantic mapping |
| FED-ADR-008 | Definitive graph traversal |
| FED-ADR-009 | Degraded operation and failure isolation |
| FED-ADR-010 | Repository release and version handling |
| FED-ADR-011 | Capability discovery and registration |
| FED-ADR-012 | ChatGPT connector compatibility |

Each ADR should include status, context, decision, alternatives, rationale, consequences, dependencies and verification evidence. Use existing numbering if present. Do not mark owner acceptance without approval; mark autonomous decisions implemented or proposed as appropriate.

## 18. Phase 15 — Documentation and deliverables

Follow existing documentation conventions. If none exist:

```text
docs/federated-mcp/
    README.md
    architecture/
    contracts/
    diagnostics/
    testing/
    operations/
    examples/
    adr/
```

Suggested semantically versioned Markdown deliverables (inspect existing versions first; never overwrite authoritative baselines):

```text
ISO_20022_Federated_MCP_Diagnostic_Report_v1.0.0.md
ISO_20022_Federated_MCP_Architecture_v1.0.0.md
ISO_20022_Federated_MCP_Tool_Contract_v1.0.0.md
ISO_20022_Federated_MCP_Identity_and_Provenance_v1.0.0.md
ISO_20022_Federated_MCP_ADR_Register_v1.0.0.md
ISO_20022_Federated_MCP_Test_Report_v1.0.0.md
ISO_20022_Federated_MCP_Operations_Guide_v1.0.0.md
ISO_20022_Federated_MCP_ChatGPT_Integration_Guide_v1.0.0.md
ISO_20022_Federated_MCP_Business_Process_Examples_v1.0.0.md
ISO_20022_Federated_MCP_Release_Notes_v1.0.0.md
```

Include Mermaid deployment/logical architecture, registration, routing, discovery, identity resolution, traversal, failure isolation and business process reconstruction diagrams.

Machine-readable artefacts where appropriate:

```text
tool-inventory.json
tool-routing-registry.json
tool-contract.schema.json
evidence-envelope.schema.json
trace-path.schema.json
source-registry.json
regression-test-results.json
```

Reuse existing equivalents; avoid competing registries and ensure schemas agree with implementation.

## 19. Acceptance criteria

1. Original five Ecore tools discoverable and executable.
2. Root cause of Unknown tool failures established and documented.
3. Both upstreams independently verified.
4. MDR capabilities discoverable and executable through proxy.
5. Registration and invocation consistent.
6. Name collisions deterministically resolved.
7. Federated search retrieves appropriate evidence from both sources.
8. Fetch resolves to correct source.
9. Legacy IDs supported.
10. Source-qualified IDs stable and collision-resistant.
11. Authority and provenance preserved.
12. Versions distinguishable where available.
13. Upstream failures isolated.
14. Health and capability discovery operational.
15. Original regressions pass.
16. New proxy/federation tests pass.
17. Architecture and contracts documented.
18. Client refresh requirements documented.
19. No authoritative source modified to conceal defects.
20. Unsupported or incomplete semantics explicitly identified.

Cross-source traversal and coverage are additional acceptance criteria for corresponding P1/P2 releases. Do not weaken criteria to claim success.

## 20. Final execution report

A. **Root cause:** actual defect, evidence and source locations.

B. **Changes implemented:** created/modified files, configuration, registration, compatibility, capabilities and decisions.

C. **Before/after capability comparison:** capability, before, after, evidence.

D. **Test results:** executed, passed, failed, skipped; mocked versus live; blockers.

E. **Final inventory:** all exposed tools, ownership and verification status.

F. **Operational instructions:** exact discovered commands for starting Ecore, MDR and proxy; capability inspection, health, unit/integration tests, discovery and representative invocations.

G. **ChatGPT integration:** refresh, reconnect, republication and configuration changes.

H. **Decisions and limitations:** autonomous decisions, owner-review assumptions, technical limitations, unsupported relationships, deferrals and outstanding verification.

I. **Release readiness:** assign one supported status: `NOT_READY`, `PARTIALLY_OPERATIONAL`, `PROXY_READY`, `CONNECTOR_VERIFICATION_REQUIRED`, `END_TO_END_VERIFIED`. Provide evidence.

## 21. Authoritative references

Use references appropriate to actual implemented versions and verify relevance:

- MCP specification: https://modelcontextprotocol.io/specification/
- ISO 20022: https://www.iso20022.org/
- EMF: https://eclipse.dev/modeling/emf/
- OMG XMI: https://www.omg.org/spec/XMI/
- W3C PROV-O: https://www.w3.org/TR/prov-o/
- W3C SHACL: https://www.w3.org/TR/shacl/
- RFC 3986: https://www.rfc-editor.org/rfc/rfc3986
- RFC 8141: https://www.rfc-editor.org/rfc/rfc8141
- SSSOM: https://mapping-commons.github.io/sssom/
- Semantic Versioning: https://semver.org/

## 22. Implementation sequence

```mermaid
flowchart TD
    A[Inspect repositories and environment] --> B[Verify independent upstream servers]
    B --> C[Capture upstream and proxy tool inventories]
    C --> D[Reproduce failure]
    D --> E[Establish root cause]
    E --> F[Restore original Ecore contract]
    F --> G[Expose MDR capabilities]
    G --> H[Implement deterministic routing]
    H --> I[Implement federated search and fetch]
    I --> J[Implement source and health discovery]
    J --> K[Implement identity and provenance]
    K --> L[Implement semantic trace capabilities]
    L --> M[Implement coverage analysis]
    M --> N[Execute regression and integration tests]
    N --> O[Generate documentation and ADRs]
    O --> P[Prepare ChatGPT connector verification]
    P --> Q[Produce final execution report]
```

Prioritise restoration and MDR exposure before advanced semantic federation. Begin immediately by inspecting the repository and runtime. Do not stop at planning.

### Proposed release milestones

| Priority | Proposed version | Scope |
|---|---|---|
| P0 | 1.0.0 | Operational federation: restore tools, MDR exposure, routing, search/fetch, health |
| P1 | 1.1.0 | Semantic federation: identity, provenance, mapping and definitive paths |
| P2 | 1.2.0 | Knowledge intelligence: coverage, related evidence, integrity and process reconstruction |

These are proposed milestones, not confirmed existing implementation versions. The target architecture, namespaces, federated search/fetch, source-qualified identity, separate source authority, mapping mechanism and degraded operation are proposed decisions subject to validation against actual repositories. Root cause, actual proxy implementation, framework version and MDR inventory remain unverified.

**End of implementation specification.**
