# ISO 20022 Federated MCP — PlantUML Inventory, Compliance and Corrective Implementation Specification

**Document version:** 1.2.0  
**Date:** 2026-12-12  
**Status:** Proposed incremental implementation specification  
**Execution environment:** Codex on Linux / Ubuntu  
**Repositories:** `mdr-fastmcp`, `proxy-fastmcp` (distinct GitHub repositories)  
**Observed readiness:** P0 live capabilities verified in sampled calls; formal compliance remains partial.

## 1. Mandate and baseline continuity

Read the following immutable baselines before implementation. This document supplements them; it supersedes earlier guidance only where explicitly identified. Document versions are not assumed to be software release versions.

| Baseline | SHA-256 |
|---|---|
| `proxy-remediation-v1.0.0.md` | `1ebbb98e10f3bf51a2584ca249500eb0377c8c989ccaeb5ff4755b5e1c1b4888` |
| `proxy-remediation-v1.1.0.md` | `f032d256d850ee7ebb7798d3b262a875601d2e21d8fb49d3aec7672b6609569e` |

Implement the complete PlantUML inventory and the corrective actions defined here. Preserve existing operational functionality, original five legacy tool contracts, upstream boundaries, source authority, provenance, security and regression tests. Do not stop at planning. Do not overwrite either baseline or discard unrelated/uncommitted work. Verify the baseline checksums locally; report discrepancies, do not silently replace files. If a baseline is unavailable, record the blocker and continue safe non-destructive discovery.

Proceed autonomously through repository discovery, implementation, local tests, integration tests and documentation. Do not deploy to production, publish externally, change permissions, or push commits without explicit authorisation. Record decisions made without owner approval as proposed or implemented, not formally accepted.

Normative language in this document expresses proposed project requirements, not requirements of the ISO 20022 standard itself.

## 2. Repository discovery and ownership

Locate both existing Git repositories and verify their configured remotes, branches, working trees, dependency lock files, MCP framework versions, transport, authentication, deployment configuration and test suites. Do not assume an organisation name, repository URL, branch or checkout location. Determine how the proxy discovers and forwards upstream tools. Establish direct upstream and proxy baselines before changing code.

| Responsibility | Accountable repository |
|---|---|
| MDR files, section indexing, diagram extraction and original assets | `mdr-fastmcp` |
| Persistent MDR document, section and diagram identifiers | `mdr-fastmcp` |
| PlantUML syntax validation and structured diagram extraction | `mdr-fastmcp` |
| Diagram/narrative comparison within a single source | `mdr-fastmcp` |
| Documentary provenance and inventory completeness | `mdr-fastmcp` |
| Public federation, tool registration, routing, source-aware fetch | `proxy-fastmcp` |
| Public Ecore identity adaptation and Ecore resolution | `proxy-fastmcp`, coordinating upstream changes if necessary |
| Governed Ecore–MDR mappings and release-aware reconciliation | `proxy-fastmcp` |
| Combined coverage, cross-source trace paths, connector compatibility | `proxy-fastmcp` |

Do not duplicate MDR parsing, indexing, asset storage or diagram identity generation in the proxy. The proxy is a consumer of the MDR service contract, not a competing source of documentary evidence. Ecore remains authoritative for the loaded structural representation; MDR remains authoritative for its retrieved documentary content. Converted PlantUML is derived evidence whose fidelity must be assessed separately from the original publication.

```mermaid
flowchart TD
    C[ChatGPT / Codex / MCP consumers] --> P[proxy-fastmcp]
    P --> E[Existing Ecore MCP]
    P --> M[mdr-fastmcp]
    M --> D[MDR documents and sections]
    M --> U[PlantUML extraction and validation]
    M --> I[Persistent identity and inventory]
    M --> O[Original diagram assets if retained]
    P --> R[Governed cross-source mapping registry]
    E --> R
    M --> R
    R --> S[Release-aware semantic reconciliation]
```

## 3. Compliance evidence from live assessments

### 3.1 Retest of 11 December 2026, 21:28 GMT

The earlier `Unknown tool` issue was no longer reproducible. ChatGPT advertised 24 tools, compared with five previously. The public capability catalogue returned 23; `mdr_reindex_mdrs` was advertised to ChatGPT but absent from `list_capabilities`. A later repeat of `list_capabilities` returned the same 23/24 discrepancy. No administrative reindexing operation was invoked. A manual connector refresh was not performed; the newer inventory was already visible.

All mandatory P0 capabilities were invoked successfully in sampled tests. Health reported both upstreams available, proxy ready and registration healthy, while routing integrity was explicitly `not_checked`.

| Population observation | Value |
|---|---:|
| Ecore objects | 258,239 |
| Ecore edges | 777,225 |
| Ecore unresolved references | 200 |
| Indexed MDR documents | 65 |

These are observations from that assessment, not fixed expected population counts. Cross-source mapping coverage was `NOT_ASSESSED`; `get_related_evidence` returned `INSUFFICIENT_EVIDENCE`, `complete: false`, and no relationships because no governed registry existed.

Exact identifier resolution correctly returned `NOT_FOUND` for `pacs.008.001.08` with seven explicitly related Ecore versions and `EXACT` for `pacs.008.001.06` via four-component matching. The federated `search` returned no records for the unavailable version 08. Native `ecore_search` retained broad keyword matching and must be distinguished from exact resolution.

MDR federated fetch distinguished document-level message IDs from section-level mentions. For Direct Account Opening, it returned three literal message names, all with version status `UNRESOLVED`, and no verified section-level versioned IDs. Raw MDR tools still exposed document-level `msg_ids` without equivalent scope qualification in sampled responses.

An explicit Ecore trace from AccountOpening to Direct resolved with a typed outbound step and path ID `ab131a259b5707870ed3fd71`. The response reported `complete: false`, `truncated: false`. The input `direction: outbound` was rejected; accepted values were `both`, `out`, `in`, but the advertised schema did not enumerate these. A filtered neighbourhood returned seven nodes, six edges and no truncation. Physical filesystem paths remained exposed in sampled graph/evidence responses.

### 3.2 PlantUML assessment of 12 December 2026

Native MDR searches for `startuml` and `plantuml`, section retrieval, federated search and federated fetch successfully returned complete PlantUML blocks. A request for 500 search results returned 100 sections spanning 44 distinct documents. This is a bounded observation, not an exhaustive inventory or a verified count of all diagrams. The previously observed denominator of 65 documents gives an indicative minimum of 44/65 (67.7%) only if the document population remains unchanged. The search cap must not be treated as the actual collection size.

| Document | Section | Current section ID | Observation |
|---|---|---:|---|
| Investment Funds 2025–2026 | Account Opening / Direct | 4971 | Sequence, two message arrows |
| Investment Funds 2025–2026 | Account Opening / Intermediary | 4972 | Sequence, four message arrows |
| FX Post Trade Confirmation 2024–2025 | Normal Scenarios | 4876 | Sequence, two message arrows |
| FX Post Trade Confirmation 2024–2025 | Specific Scenarios | 4877 | PlantUML search match |
| Account Switching 2025–2026 | Rejection | 3809 | PlantUML search match |
| FITRR Trade Repository Reporting May 2024 | Query message responded | 4758 | PlantUML search match |
| Corporate Actions 2025–2026 | Scenario 13 | 4498 | Four blocks, mixed communication/sequence |
| Payments Mandates 2023–2024 | Mandate Acceptance Report | 5703 | Three sequence blocks |
| Cheques Management 2023–2024 | Scope | 4365 | PlantUML search match |
| ESAP Metadata Reporting | BusinessRoles and Participants | 4599 | Two blocks, structural and state-like notation |

All sampled current MDR results retained collection revision `iso20022-mdr-part1-20261211`. Section IDs changed from 1569 to 4971 (Direct) and 1570 to 4972 (Intermediary) without a visible revision change. Old identifiers were not retested. Investigate whether row identifiers are unstable, whether old IDs resolve incorrectly, and whether the collection revision is tied to actual content/index generations.

The parsed Direct and Intermediary diagrams omit optional status reporting present in the accompanying narrative. This is a verified difference between representations, not automatically an error in the original figure. Payments Mandates Scenario B narrative describes debtor initiation while its parsed diagram depicts creditor initiation. ESAP structural arrows suggest generalisation but their semantics have not been validated against the original figure. PlantUML compilation, original image fidelity and actual original-image retention were not verified.

## 4. Consolidated non-conformity register

Preserve v1.1.0 NCR identifiers and historical evidence. Status below is a live sampled assessment, not formal closure. Implement the original acceptance tests plus the additional tests in this document.

| ID | Finding | Current disposition | Owner | Proposed priority |
|---|---|---|---|---|
| NCR-001 | Discovery and routing | Substantially remediated; catalogue discrepancy remains | proxy | P0 |
| NCR-002 | Version-exact identifier resolution | Sampled pass; regression protect | proxy | P0 |
| NCR-003 | MDR section message scope | Federated sampled pass; raw upstream scope remains unclear | mdr, proxy adapter | P0 |
| NCR-004 | Diagram evidence retrieval | PlantUML accessible; original assets/fidelity unverified | mdr | P1 |
| NCR-005 | Deployment-dependent Ecore resource identity | Partial; physical paths remain exposed | proxy, Ecore dependency | P1 |
| NCR-006 | Release-aware semantic federation | Defensive unsupported states; mapping registry absent | proxy | P0 safety / P1 functionality |
| NCR-007 | 24 advertised vs 23 catalogued tools | Reproducible discrepancy | proxy | P0 discovery/security |
| NCR-008 | Traversal input schema does not enumerate constraints | Open | proxy | P1 |
| NCR-009 | Trace completeness semantics unclear | Open | proxy | P1 |
| NCR-010 | MDR section identity/revision drift | New; old ID behaviour unverified | mdr, proxy compatibility | P0 identity safety |
| NCR-011 | No individually identifiable diagram records | New; not observed in interfaces | mdr | P1 |
| NCR-012 | Diagram/narrative inconsistency and unverified conversion fidelity | New; sampled differences | mdr, proxy reconciliation | P1 |
| OBS-001 | 200 unresolved Ecore references | Investigate without modifying model to hide issues | proxy, Ecore dependency | P1 |
| OBS-002 | Broad native Ecore search | Document distinction from exact search | proxy | P1 |
| OBS-003 | Consumer-visible MDR administrative reindex | Verify access controls; isolate administration | mdr, proxy | P0 |
| OBS-004 | Raw MDR document-level message metadata | Clarify scope upstream | mdr | P0 |

## 5. Persistent documentary identity and revision semantics

`mdr-fastmcp` MUST own logical identities. An SQLite row number, heading text alone, physical filename alone, content hash alone or section ordinal alone MUST NOT be treated as a persistent identifier. Inspect existing persistent source identifiers and migration facilities before selecting the scheme.

Separate document logical identity, publication/release identity, section logical identity, diagram logical identity, content revision, extraction revision and index generation. A document edition can contain multiple revisions of a derived representation. A content checksum detects change but does not by itself establish logical continuity. Use persistent registry mappings or other demonstrably stable source locators, collision checks and an explicit ambiguity workflow. Retain current row IDs only as generation-scoped locators. Preserve source file and heading path as provenance, not sole identity. Do not invent a registered URN namespace.

Requirements:

- Reindexing unchanged content preserves logical IDs and evidence retrieval.
- Editing a diagram creates a distinguishable diagram revision without silently changing the logical identity when continuity is established.
- Insertions/reordering do not reassign existing logical IDs to unrelated sections or diagrams.
- Split/merge/rename ambiguity is represented explicitly; never silently select a new target.
- Old source-qualified IDs and URLs either resolve to the original evidence, redirect with explicit identity history, or return a structured stale/unavailable result. They MUST NOT resolve to unrelated content even if a row number is reused.
- Preserve legacy `mdr:v1` identifiers as aliases where safe. Define a new versioned identifier contract only if needed; proxy must route both contracts correctly.
- Distinguish collection revision from publication release, extraction version and index generation; record a manifest digest or equivalent immutable snapshot marker. Changed indexed content must be detectable by consumers.
- Use transactional index/registry updates; failed reindex does not publish an inconsistent snapshot.

Test fixtures: historical Direct 1569 / current 4971 and Intermediary 1570 / current 4972, both previously labelled with the same collection revision. If historical evidence cannot be recovered, report that explicitly; do not invent aliases or historical content.

## 6. Exhaustive PlantUML inventory (Q1)

The existing search result cap prevents a defensible total. Implement inventory as an explicit structured capability in `mdr-fastmcp` rather than attempting to infer completeness from full-text search. Codex MUST execute the inventory against the actual local indexed corpus and produce its results, not just add a tool or reuse the observed 100/44 sample.

### 6.1 Enumeration algorithm

1. Capture an immutable or consistency-checked source/index snapshot and enumerate all documents in scope, including documents with zero diagrams and any inaccessible/unindexed files.
2. Enumerate every section and every PlantUML block using a Markdown-aware parser; handle multiple blocks in a section, fences of differing lengths, language case, malformed/unclosed fences and multiple UML units inside a block. Avoid treating quoted examples and search-highlight snippets as actual source blocks.
3. Assign persistent identities and record source locators (heading hierarchy, section identity, local block position, line ranges or byte ranges where reliable).
4. Classify diagram types from syntax/parser evidence, not solely from file title or business-domain keywords. Support sequence, class/structural, activity, state, use case, component/communication, mixed, other and unknown. Retain classification method and confidence/status; ambiguous constructs MUST remain ambiguous.
5. Extract participants, messages, relations and fragment/control structures where supported. Preserve raw PlantUML unchanged, including directives and labels; keep normalised representation separate.
6. Validate syntax using a pinned, offline or appropriately isolated PlantUML renderer/parser. Count valid, invalid, unsupported and not-assessed separately. Do not confuse syntax validity with fidelity or semantic validity.
7. Track original asset availability and transformation provenance. Retain explicit unknown/not-assessed states.
8. Compute counts per document, business domain, publication release, diagram type, validation status, and original asset status. Keep multi-label domain counts separate from totals. Business domain classification must use source metadata or explicit curated mappings; unknown domain is a valid result.
9. Reconcile direct source scan with indexed inventory. Report unreadable documents, unmatched blocks, extraction failures, pagination inconsistencies and index lag. Never silently exclude failures.
10. Export machine-readable and human-readable inventories and verify totals against the snapshot. Re-run enumeration against unchanged content to verify deterministic identities/counts.

### 6.2 Pagination and completeness

Use bounded cursor-based pagination or equivalent stable enumeration. Cursor must bind to filters, sort order and snapshot; reject invalid/stale cursors explicitly. Default and maximum page sizes must be documented in the MCP schema. Return `next_cursor`, `complete`, `snapshot_id`, and total where reliably available. Define `complete` as completion of the requested inventory under a consistent snapshot, not simply that the page is full or no next page is returned after a failure. Expose partial results and errors. Test a corpus exceeding 100 matches, multiple pages, zero results, exact page boundaries and concurrent reindex.

### 6.3 Inventory output model

| Field | Requirement |
|---|---|
| `diagram_id` / `diagram_revision` | Persistent logical ID and distinct revision |
| `document_id`, `section_id` | Persistent source references; distinguish local row locator |
| `publication_release`, `source_revision`, `snapshot_id` | Explicit release/index distinctions |
| `heading_path`, `title`, `block_ordinal`, `source_locator` | Traceable document context |
| `diagram_type`, `classification_status`, `classification_method` | Evidence-based classification |
| `business_domain`, `domain_assignment_method` | Source-backed or explicitly curated classification |
| `plantuml_sha256`, `source_asset_id` | Raw source integrity and original asset linkage if present |
| `syntax_status`, `semantic_status`, `fidelity_status` | Separate independent assessment dimensions |
| `participant_count`, `message_count`, `relationship_count` | Nullable for unsupported diagram types; never substitute zero for unknown |
| `citation_url`, `provenance` | Resolvable evidence and extraction lineage |

Suggested outputs (adapt to repository conventions): `mdr-plantuml-inventory-v1.0.0.json`, `mdr-plantuml-inventory-v1.0.0.csv`, `mdr-plantuml-inventory-v1.0.0.md`, `mdr-plantuml-inventory-summary-v1.0.0.json`. Include per-document rows even where diagram count is zero. CSV may flatten metadata but JSON remains the lossless inventory. Version against existing outputs rather than overwriting authoritative history.

## 7. Documentary extraction, validation and fidelity

`mdr-fastmcp` MUST preserve raw PlantUML source, section narrative, captions, diagram order, original assets where available and extraction lineage. Do not rewrite source diagrams to match inferred expectations. Distinguish originally published visual evidence, machine-converted PlantUML, parser-derived structure and human-curated corrections. A human-corrected variant must not overwrite the raw extraction.

Use source-specific parsers and explicit unsupported constructs. For sequence diagrams preserve actor/participant declarations, aliases, lifelines, arrow direction and style, labels, qualifiers, notes, groups, nesting, loops, alternatives, optional fragments and ordering constraints. Do not flatten `par`/`alt` into a single mandatory total order. For structural diagrams distinguish association, dependency, generalisation, aggregation and composition only where syntax supports it; no automatic OWL subclass/identity assertions. For activity/state/communication diagrams preserve relevant graph structure and typed transitions where supported.

Validate in a constrained environment: disable untrusted external includes/network access, file reads, arbitrary directives that access host resources, and executable extensions as applicable; isolate rendering with time/memory/output limits. Treat diagram text as data. Keep validation diagnostics bounded and sanitised. Validate actual installed PlantUML/runtime versions and record them. Do not send private MDR content to a public rendering service.

Retain original assets locally where authorised and available. Provide separate asset IDs, media type, checksum, size, provenance and access-controlled retrieval. If originals are missing, return `ORIGINAL_UNAVAILABLE`; if visual equivalence was not assessed, return `NOT_ASSESSED`. Do not claim fidelity from syntax alone or infer original image content from converted code. Support original-versus-derived verification via documented human or validated automated comparison.

## 8. Diagram and narrative reconciliation

Single-source comparison belongs in `mdr-fastmcp`: extract explicit narrative mentions with supporting spans, compare them to parsed diagram elements, and report differences as findings rather than silently adding or deleting messages. Distinguish omission, optionality, role ambiguity, direction mismatch, ordering ambiguity, and unsupported parsing. The same source may contain alternative levels of detail; difference is not proof of a normative contradiction.

Cross-source comparison belongs in `proxy-fastmcp`: combine the MDR narrative/diagram findings with verified Ecore objects and references, preserving release context and mapping assertion status. Do not assert that a named participant or message is an exact Ecore object solely because labels match. Resolve version-specific identifiers only with verified evidence.

```mermaid
flowchart LR
    N[MDR narrative] --> M[mdr-fastmcp comparison]
    D[Parsed PlantUML] --> M
    A[Original asset] -. fidelity verification .-> M
    M --> P[proxy-fastmcp reconciliation]
    E[Ecore typed graph] --> P
    R[Governed release-aware mappings] --> P
    P --> F[Evidence-backed findings and trace paths]
```

## 9. Federated identity, mappings and semantic graph

Implement the governed mapping registry required in v1.0.0/v1.1.0 in `proxy-fastmcp` or reuse an existing governed registry. Registry records MUST distinguish source identity, source entity revision, target identity, target revision, predicate, assertion status, mapping method, supporting evidence, mapping revision, creator/reviewer and lifecycle status. Include explicit release compatibility or unresolved status. Do not mark owner approval without evidence.

Candidate predicates include `documents`, `depicts`, `references`, `correspondsTo`, and `derivedFrom`; define their semantics and direction before use. Avoid `owl:sameAs` for documentary associations or `rdfs:subClassOf` for unvalidated graphic arrows. Consider existing mapping formats such as SSSOM only where semantics fit; use PROV-O where RDF publication is appropriate. Keep curated and inferred assertions distinct.

Candidate Ecore bindings (verify actual classifier and structural feature definitions): actor/participant → `Participant` or `BusinessRole`; message arrow → `MessageTransmission`; label → `MessageDefinition` or other message concept; sender/receiver → `MessageTransmission.send` / `.receive`; ordering → `BusinessTransaction.transmission` only when compatible with actual semantics; diagram context → `BusinessProcess` or `BusinessTransaction`. Validate `MessageTransmission.derivation` and `BusinessProcess.businessProcessTrace` against live model data. Missing links, releases or ambiguous matches must remain unresolved. Never infer temporal ordering from arbitrary graph adjacency.

Use deployment-independent public logical Ecore resource identifiers with backward-compatible resolution of historic evidence IDs, graph IDs and unique XMI IDs. Coordinate any necessary upstream Ecore changes explicitly; the two named repositories are the primary implementation scope, not permission to rewrite a third repository. Do not expose filesystem paths in new public contracts or error messages. Preserve exact trace steps, direction, reference type, source authority, edge index and provenance. Document legacy contract exceptions and migration plan.

## 10. Discovery, security and remaining operational corrections

Reconcile actual proxy `tools/list`, ChatGPT-advertised inventory and `list_capabilities` by access profile and snapshot. Use one authoritative routing registry or equivalent generated source of truth. Consumer tools MUST be read-only. Keep `mdr_reindex_mdrs` outside the consumer capability surface unless explicitly required and protected by a separate administrative access policy. Do not invoke it from ordinary compliance tests; test administrative behaviour only in a controlled fixture/environment with appropriate authority. Upstream must independently enforce reindex authorisation, not trust the proxy to be the only guard. Distinguish stale connector cache from actual server exposure through direct discovery. Do not claim a connector refresh from server notifications alone.

Advertise actual enum and range constraints for traversal (`both`, `out`, `in`, depth 0..5 and other observed bounds; verify implementation); support aliases only if deliberately documented. Define `complete`, `truncated`, depth-bound exhaustion, unresolved references, path-limit exhaustion and source availability independently. A found path does not imply all paths were enumerated. Return reason codes and effective bounds. Test determinism within a snapshot, cycles and multiple paths.

Investigate the 200 reported unresolved Ecore references using actual source diagnostics. Classify missing resources, unresolved proxies, external dependencies, indexing limitations, expected absence or genuine integrity defects. Do not treat the count as fixed or assume each is a distinct metamodel violation. Produce a classified report and reproducible examples; coordinate upstream fixes if needed, do not alter authoritative resource data to hide failures.

Preserve exact federated identifier resolution and clarify broad native search semantics. Qualify raw MDR `msg_ids` as document-scoped, expose section-level literal references and exact ID assertions separately. Keep legacy fields compatible and document their scope.

## 11. Dependency ordering and integration contract

Implement MDR capabilities first, publish a local versioned contract fixture, then integrate the proxy. Proxy tests may use fixtures during parallel development but MUST include actual upstream integration before release. Use existing package/runtime conventions. Do not introduce a shared runtime dependency or Git submodule merely for contract sharing; exchange versioned schema and fixture artefacts using the existing release mechanism.

```mermaid
flowchart TD
    A[Inspect both repositories and baseline tests] --> B[mdr-fastmcp persistent IDs and snapshot contract]
    B --> C[mdr-fastmcp inventory and extraction]
    C --> D[mdr-fastmcp validation and provenance]
    D --> E[Publish local contract schema and fixtures]
    A --> F[proxy-fastmcp discovery and security fixes]
    E --> G[proxy-fastmcp routing and compatibility]
    F --> G
    G --> H[proxy-fastmcp Ecore resolution and governed mappings]
    H --> I[Cross-source reconciliation and coverage]
    I --> J[Live integration and connector retest]
```

All new interfaces must have versioned JSON schemas, documented error/status semantics and contract tests. Prefer additive evolution. Proposed names below may be adapted to existing conventions with an ADR and compatibility mapping. Return structured MCP content consistent with the supported protocol. Avoid claiming unsupported features through tool descriptions. All consumer capabilities in Section 12 are read-only, including validation of already indexed evidence; any mutation or maintenance belongs in an administrative surface.

## 12. MCP capability implementation — separate repository work packages

### 12.1 Work package MDR — `mdr-fastmcp`

Implement native documentary and diagram tools. Names in the first column are proposed native names; the second column is the expected namespaced proxy exposure. The proxy does not implement the algorithms behind these tools.

| Native MDR tool | Proxy exposure | Inputs (proposed) | Output responsibility |
|---|---|---|---|
| `list_diagrams` | `mdr_list_diagrams` | document_id?, section_id?, domain?, type?, cursor?, limit?, snapshot_id? | Complete paginated inventory |
| `search_diagrams` | `mdr_search_diagrams` | query, participant?, message?, diagram_type?, domain?, cursor?, limit?, snapshot_id? | Filtered evidence matches and scope |
| `get_diagram` | `mdr_get_diagram` | diagram_id, diagram_revision? | Raw PlantUML, source locators and provenance |
| `parse_diagram` | `mdr_parse_diagram` | diagram_id, diagram_revision? | Typed intermediate representation and diagnostics |
| `validate_diagram` | `mdr_validate_diagram` | diagram_id, diagram_revision? | Syntax and structural assessment, separate fidelity status |
| `get_original_diagram` | `mdr_get_original_diagram` | diagram_id, diagram_revision? | Original asset descriptor/resource or explicit unavailable |
| `compare_diagram_narrative` | `mdr_compare_diagram_narrative` | diagram_id, diagram_revision? | Source-local findings with spans |
| `get_diagram_provenance` | `mdr_get_diagram_provenance` | diagram_id, diagram_revision? | Documentary/extraction lineage |
| `get_inventory_summary` | `mdr_get_inventory_summary` | snapshot_id?, domain? | Aggregate counts and completeness |

Reuse existing `list_mdrs`, `search_mdr`, `read_section`, `read_mdr` and preserve legacy clients. Add stable identity resolution/alias support to existing section retrieval where compatible, or expose a separate versioned method. Do not expose unqualified document-level message IDs as section assertions. Ensure read operations do not alter the index. Produce native contract schemas, golden fixtures and inventory exports.

### 12.2 Work package PROXY — `proxy-fastmcp`

Expose namespaced MDR tools by forwarding to the upstream MDR implementation. Validate that schemas and descriptions match upstream, preserve structured results and provenance, handle pagination and snapshots without losing metadata, and translate errors without masking failures. Never re-parse raw Markdown or PlantUML as the proxy's authoritative extraction process.

| Proxy-owned tool | Inputs (proposed) | Responsibility |
|---|---|---|
| `resolve_diagram_elements` | diagram_id, diagram_revision?, sources?, target_release? | Resolve MDR parsed elements against Ecore; return candidates and assertion status |
| `reconcile_diagram` | diagram_id, diagram_revision?, target_release?, include_trace? | Combine source-local findings, Ecore references and governed mappings |
| `get_diagram_provenance` | diagram_id, diagram_revision?, include_mappings? | Compose upstream provenance with proxy mapping/reconciliation lineage |
| `get_related_evidence` (extend) | identifier, optional compatible filters | Retrieve explicit approved relations and clearly labelled candidates |
| `get_trace_path` (extend) | existing arguments; additive source-aware options where supported | Cross-source paths only via evidenced mappings; retain legacy Ecore traversal |
| `get_coverage` (extend) | optional filters/snapshot | Distinguish upstream populations, diagram inventory and assessed mapping coverage |
| `resolve_identifier` (extend) | existing arguments; additive type/release filters | Route stable documentary and diagram IDs; preserve exact message resolution |

Retain all original tools and existing federated capabilities. Add diagram evidence to existing `search`/`fetch` only when compatible with citable evidence contracts and stable IDs; otherwise use richer federated/diagram-specific tools. Preserve `get_diagram_provenance` as a proxy-composed view distinct from native `mdr_get_diagram_provenance`. Do not silently invent cross-source paths when mappings are absent.

### 12.3 Illustrative response contracts

These examples are proposed shapes, not current live responses. IDs shown as placeholders must not be used as real records.

```json
{
  "snapshot_id": "<snapshot>",
  "items": [{"diagram_id":"<persistent-id>","diagram_revision":"<revision>","document_id":"<doc-id>","section_id":"<section-id>","diagram_type":"sequence","syntax_status":"NOT_ASSESSED","fidelity_status":"NOT_ASSESSED"}],
  "next_cursor": null,
  "complete": true,
  "errors": []
}
```

Example structured parse based on the sampled Direct Account Opening block (illustrative proposed output, not a verified Ecore mapping):

```json
{
  "diagram_id": "<persistent-id>",
  "diagram_type": "sequence",
  "participants": [
    {"id":"AO","name":"Account Owner","uml_type":"actor"},
    {"id":"AS","name":"Account Servicer","uml_type":"actor"}
  ],
  "messages": [
    {"sequence":1,"sender":"AO","receiver":"AS","label":"AccountOpeningInstruction"},
    {"sequence":2,"sender":"AS","receiver":"AO","label":"AccountDetailsConfirmation (ACCO)","name":"AccountDetailsConfirmation","qualifier":"ACCO"}
  ],
  "fragments": [],
  "parse_status": "SUPPORTED",
  "provenance": {"source_id":"mdr","observed_section_row_id":4971,"original_image_validated":false}
}
```

Example proxy resolution envelope when no version-specific mapping has been established:

```json
{
  "diagram_id":"<persistent-id>",
  "status":"INSUFFICIENT_EVIDENCE",
  "complete":false,
  "elements":[{"element_id":"AO","label":"Account Owner","candidates":[],"assertion_status":"UNRESOLVED"}],
  "source_revisions":{"mdr":"<source-revision>","ecore":"<source-revision>"},
  "findings":[]
}
```

Do not hard-code these fixtures into production responses. Actual schema must support partial extraction, multiple candidates, unsupported syntax, stale identities and unavailable sources. Define status values precisely and use consistent naming across both repositories.

## 13. Golden acceptance examples

Retain source evidence and exact raw blocks as fixtures, with verified content hashes and source locators. The following observed extracts are suitable initial cases. Current numeric section IDs are historical observations only; discover fresh IDs before running live tests.

### 13.1 Direct Account Opening

Source: [Investment Funds MDR, Direct](https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_InvestmentFunds_2025_2026_v2.md?section=4971).

```plantuml
@startuml
actor "Account Owner" as AO
actor "Account Servicer" as AS

AO -> AS : AccountOpeningInstruction
AS -> AO : AccountDetailsConfirmation (ACCO)
@enduml
```

Expected extraction: two actors, two arrows, ACCO qualifier retained. Narrative additionally mentions optional AccountManagementStatusReport (RECE/ACCP). Comparison MUST flag the narrative-only mention, not insert it into raw PlantUML. Ecore AccountOpening BusinessProcess XMI ID `_1w24UGrNEee9eYE-4rnOkw`; Direct transaction `_ZSgL4GrOEeeAfpLSpmgA2Q`. Verify explicit `BusinessProcess.businessProcessTrace` live. Cross-source association remains a candidate unless supported by a governed mapping.

### 13.2 Intermediary Account Opening

Source: [Investment Funds MDR, Intermediary](https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_InvestmentFunds_2025_2026_v2.md?section=4972).

```plantuml
@startuml
actor "Account Owner"
actor "Intermediary"
actor "Account Servicer"

"Account Owner" -> "Intermediary" : AccountOpeningInstruction
"Intermediary" -> "Account Servicer" : AccountOpeningInstruction
"Account Servicer" -> "Intermediary" : AccountDetailsConfirmation (ACCO)
"Intermediary" -> "Account Owner" : AccountDetailsConfirmation (ACCO)
@enduml
```

Expected: three actors, four arrows, repeated message names retained as distinct occurrences. Narrative permits multiple intermediaries and optional reports; diagram represents one intermediary. Preserve the distinction.

### 13.3 FX Post Trade Confirmation

Source: [FX Post Trade Confirmation, Normal Scenarios](https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_FXPostTradeConfirmation_2024_2025_v2.md?section=4876).

```plantuml
@startuml
participant "FX Trading Member" as FXTradingMember
participant "CMU" as CMU

FXTradingMember -> CMU : ForeignExchangeTradeConfirmationRequest
CMU --> FXTradingMember : ForeignExchangeTradeConfirmationStatusAdvice
@enduml
```

Expected: preserve aliases and solid/dashed arrow distinction; do not equate dashed arrow with a particular business acknowledgement without evidence.

### 13.4 Multi-diagram and structural fixtures

- [Payments Mandates, section 5703](https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_PaymentsMandates_2023_2024_v2.md?section=5703): three separate diagrams. Scenario A has four lifelines and six arrows; Scenario B has a sampled narrative/direction mismatch. Validate against the original source figure before assigning conversion defect.
- [ESAP Metadata Reporting, section 4599](https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_ESAP_Metadata_Reporting_v2.md?section=4599): two distinct blocks; preserve generalisation-like arrows and state-like syntax without asserting ontology semantics.
- [Corporate Actions, section 4498](https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_CorporateActions_2025_2026_v2.md?section=4498): four distinct diagrams; mixed diagram families, coloured arrows, multiline labels, repeated A/B/D labels. Preserve all distinct occurrences, classify uncertain structures explicitly.

## 14. Additional regression and conformance tests

Execute all applicable v1.0.0 and v1.1.0 tests (including the 43 additional tests in v1.1.0). Preserve their IDs and report skipped/deferred cases explicitly. The following tests supplement those baselines. Tests may be split into subcases but retain traceability. Run fixture, real local upstream, real proxy and connector tests separately. No mocked test establishes live integration conformance.

### 14.1 `mdr-fastmcp` tests

| ID | Test and expected result |
|---|---|
| MDR12-001 | Enumerate all documents, including zero-diagram documents; snapshot reconciles with source manifest. |
| MDR12-002 | Corpus over 100 matches: pagination visits each item exactly once. |
| MDR12-003 | Multiple diagrams per section receive distinct persistent IDs. |
| MDR12-004 | Fenced blocks, varying fences and malformed blocks handled with diagnostics. |
| MDR12-005 | Multiple UML units in one fence represented separately or explicitly unsupported. |
| MDR12-006 | Diagram classifications preserve unknown/mixed cases. |
| MDR12-007 | Repeated inventory on unchanged snapshot has deterministic counts and IDs. |
| MDR12-008 | Unreadable/unindexed documents cause explicit incomplete status. |
| MDR12-009 | Concurrent reindex cannot silently mix snapshots in paginated output. |
| MDR12-010 | Stable IDs persist after unchanged reindex. |
| MDR12-011 | Insert/reorder blocks or sections: existing identities not reassigned. |
| MDR12-012 | Changed diagram creates distinguishable content revision. |
| MDR12-013 | Ambiguous rename/split/merge returns explicit ambiguity. |
| MDR12-014 | Historical 1569/1570 IDs resolve safely or fail explicitly; never wrong evidence. |
| MDR12-015 | Row reuse cannot redirect a legacy evidence ID to unrelated content. |
| MDR12-016 | Document release and index/extraction revisions are separately represented. |
| MDR12-017 | Direct diagram extracts two actors and two messages, preserving ACCO. |
| MDR12-018 | Intermediary extracts three actors and four occurrences. |
| MDR12-019 | FX aliases and arrow styles preserved. |
| MDR12-020 | Payments Mandates three blocks individually identifiable. |
| MDR12-021 | Corporate Actions four blocks and multiline labels retained. |
| MDR12-022 | ESAP structural/state-like blocks separately classified or flagged ambiguous. |
| MDR12-023 | Optional/alternative/parallel fragments retained without flattening. |
| MDR12-024 | Valid, invalid and unsupported PlantUML statuses differentiated. |
| MDR12-025 | Untrusted includes/network/file access blocked in validation sandbox. |
| MDR12-026 | Original asset retrieval returns checksum/media type or explicit unavailable. |
| MDR12-027 | Fidelity remains NOT_ASSESSED unless comparison evidence exists. |
| MDR12-028 | Direct narrative-only status message reported, raw diagram unchanged. |
| MDR12-029 | Scenario B direction mismatch reported with supporting spans. |
| MDR12-030 | Document IDs, section IDs and literal message references remain scoped. |
| MDR12-031 | Original source, raw extraction and curated variant provenance distinguished. |
| MDR12-032 | Native read methods do not mutate index. |
| MDR12-033 | Reindex authorisation enforced on upstream, tested in isolated fixture. |
| MDR12-034 | JSON/CSV/Markdown inventory totals reconcile with snapshot. |

### 14.2 `proxy-fastmcp` tests

| ID | Test and expected result |
|---|---|
| PRX12-001 | All original tools remain advertised and executable. |
| PRX12-002 | Proxy catalogue and actual discovery agree for each access profile. |
| PRX12-003 | Consumer cannot invoke administrative reindex; stale advertised route fails safely. |
| PRX12-004 | Native diagram tools appear under documented MDR namespace. |
| PRX12-005 | Forwarded schemas and constraints agree with upstream contract. |
| PRX12-006 | Every advertised consumer route has a valid executable mapping. |
| PRX12-007 | Inventory pagination/snapshot/completeness metadata preserved end to end. |
| PRX12-008 | Raw PlantUML survives forwarding byte-for-byte where text transport permits; checksum agrees. |
| PRX12-009 | Diagram IDs and revisions preserved; proxy does not generate competing IDs. |
| PRX12-010 | Legacy MDR and Ecore evidence IDs still resolve safely. |
| PRX12-011 | Stale MDR IDs do not return unrelated evidence. |
| PRX12-012 | Original asset reference and access policy preserved; unavailable asset explicit. |
| PRX12-013 | Source-local findings forwarded unchanged, cross-source findings separately identified. |
| PRX12-014 | `pacs.008.001.08` absent fixture does not resolve as 06; related versions labelled. |
| PRX12-015 | `pacs.008.001.06` positive fixture matches four components. |
| PRX12-016 | Native broad Ecore search described distinctly from exact resolution. |
| PRX12-017 | Ambiguous participant/message labels do not yield asserted identity. |
| PRX12-018 | Mapping records preserve release, predicate, evidence and assertion status. |
| PRX12-019 | Unapproved/inferred mappings not silently promoted to authoritative. |
| PRX12-020 | Cross-release mismatch reported; index revision not treated as publication release. |
| PRX12-021 | Missing mapping returns insufficient evidence rather than fabricated path. |
| PRX12-022 | Approved fixture mapping enables traceable cross-source path. |
| PRX12-023 | Ecore trace retains typed directional steps and source provenance. |
| PRX12-024 | Traversal schema advertises actual enum/range constraints. |
| PRX12-025 | Completeness/truncation/depth/path-limit states are distinct and tested. |
| PRX12-026 | Public logical resource IDs independent of deployment path; legacy aliases resolve. |
| PRX12-027 | Physical paths absent from new public contracts/errors; exceptions documented. |
| PRX12-028 | Ecore/MDR outages isolated, no fabricated empty success. |
| PRX12-029 | Coverage separates populations, diagram counts and assessed mapping coverage. |
| PRX12-030 | Unresolved Ecore references classified with evidence and limitations. |
| PRX12-031 | Governance and access constraints retained on original asset links. |
| PRX12-032 | Connector discovery comparison distinguishes server state from cached inventory. |
| PRX12-033 | Direct and Intermediary end-to-end evidence, narrative and diagrams retrievable. |
| PRX12-034 | Reconciliation reports optional narrative message without changing diagram source. |

For each test record ID, repository, commit, dependency version, test level, input fixture/snapshot, expected and actual results, status, evidence path and reason for skip/failure. Test against actual Linux commands discovered in the repositories. Do not invent command lines or assert success without running them.

## 15. Release gates and acceptance criteria

### P0 — operational safety and compatibility

- Original five tools and required management capabilities pass live integration tests.
- Discovery matches catalogue per authorised access profile; administrative reindex is isolated.
- Exact message version resolution and scoped metadata protected by regression tests.
- Historical documentary identities cannot silently resolve to wrong evidence; index/content revision distinctions explicit.
- Upstream failures isolated; partial and unavailable responses truthful.
- Original baselines remain intact and mandatory original tests pass or blockers explicitly prevent release.

### P1 — machine-readable diagram evidence and semantic federation

- Exhaustive inventory executed on actual MDR corpus with reconciled totals and snapshot provenance.
- Individually identifiable diagram records and stable revision handling verified.
- Native diagram tools operational and proxy routes verified end to end.
- Syntax validation, source-local comparison and original asset/fidelity statuses are explicit.
- Governed mapping registry operational with at least one evidenced, release-aware acceptance scenario; unresolved links remain explicit.
- Trace contracts, logical resource identity and scoped provenance verified; Ecore unresolved reference investigation documented.
- Original diagram retrieval requirement remains open wherever assets are unavailable; report affected cases rather than claiming full fidelity.

### P2 — extended knowledge intelligence

- Cross-source coverage computed only where assessment evidence exists, with explicit denominators and unassessed populations.
- Broader reconciliation across supported diagram families, release histories and business domains.
- Evidence-backed business process maps and choreography generation with distinctions between source and enriched representations.

Do not declare a gate passed solely because tools are discoverable. If prerequisites are absent, preserve working functionality and report deferred scope, blocking evidence and proposed next action. Do not weaken acceptance criteria to claim compliance.

## 16. Deliverables, ADRs and execution report

Use each repository's existing documentation/test conventions. Keep native MDR contract and inventory artefacts in `mdr-fastmcp`; keep federation contract, mapping registry, cross-source reconciliation and integration reports in `proxy-fastmcp`. Maintain one authoritative source for each artefact; references and versioned contract fixtures are permitted, competing implementations are not.

| Repository | Required deliverables |
|---|---|
| mdr-fastmcp | Complete inventory JSON/CSV/Markdown and summary; snapshot manifest; stable identity/alias migration design; diagram schemas; parser/validator and original-asset handling; source-local findings; native regression results; operations/migration instructions; ADR updates |
| proxy-fastmcp | Federated tool inventory and routing catalogue; contract compatibility matrix; governed mapping schema/registry and provenance; Ecore identity migration; cross-source reconciliation/coverage reports; unresolved reference analysis; proxy and integration test results; connector refresh/verification instructions; ADR updates |

Record ADRs for repository ownership, persistent identity, revision model, inventory completeness, parser/classifier selection, validation isolation, original asset policy, capability namespace and admin isolation, mapping predicates/release alignment, and public Ecore identity. Use actual existing ADR numbering; avoid duplicates. Record alternatives, rationale, consequences, owner approval status and test evidence.

Final report MUST provide both repository paths/remotes (sanitised), branches and commit identifiers; implementation changes per repository; original and additional test totals by level; actual inventory counts by document/type/domain; all NCR statuses with closure evidence; known original asset/fidelity gaps; source and contract versions; migration/rollback instructions; exact local commands for reproduction; remaining blockers and owner-review decisions. Assign release readiness from the original baseline vocabulary (`NOT_READY`, `PARTIALLY_OPERATIONAL`, `PROXY_READY`, `CONNECTOR_VERIFICATION_REQUIRED`, `END_TO_END_VERIFIED`) and distinguish P0/P1/P2 gates. If ChatGPT end-to-end verification cannot be executed from Codex, report `CONNECTOR_VERIFICATION_REQUIRED` rather than asserting it.

## 17. References and change history

Use installed-version authoritative documentation for MCP, PlantUML and relevant frameworks. Reference ISO 20022 official repository (https://www.iso20022.org/), MCP specification (https://modelcontextprotocol.io/specification/), PlantUML language documentation (https://plantuml.com/), EMF (https://eclipse.dev/modeling/emf/), W3C PROV-O (https://www.w3.org/TR/prov-o/), SHACL (https://www.w3.org/TR/shacl/) and SSSOM (https://mapping-commons.github.io/sssom/) where applicable. These references are implementation guidance; validate the actual supported versions locally.

| Version | Change |
|---|---|
| 1.0.0 | Original diagnostic, federation and remediation baseline |
| 1.1.0 | Corrective specification for six original NCRs and 43 additional tests |
| 1.2.0 | PlantUML exhaustive inventory, persistent diagram/section identity, repository-separated work packages, remaining/new compliance findings, 68 supplementary tests and release gates |

Decisions proposed without explicit owner approval include the specific tool names, new NCR numbering/severity, cursor/snapshot strategy, persistent identity design constraints and release gate ordering. The repository ownership boundary is explicitly requested by the project owner. Actual source inventory, old identifier behaviour, upstream implementation, original figure retention, syntax/fidelity validation and internal regression results remain to be established by Codex. The 100-section/44-document result is not a full inventory.

## 18. Codex execution instruction

Read both previous baselines and this specification. Locate the two distinct GitHub repositories and inspect them independently. Implement the MDR-owned identity, inventory and diagram contract first, then integrate through the proxy-owned federation and semantic reconciliation work package, while addressing outstanding P0 discovery/security issues in parallel where safe. Execute the actual exhaustive inventory, all baseline and supplementary tests, and produce repository-specific documentation and a combined compliance report. Preserve existing functionality and source authority. Do not stop at planning; proceed through implementation and verification without unnecessary approval requests. Report any blockers, unsupported capabilities, deviations and decisions requiring owner review. Do not deploy or publish externally without authorisation.

**End of specification.**
