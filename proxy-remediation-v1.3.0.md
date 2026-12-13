# ISO 20022 Federated MCP — Business Process Inventory and Semantic Reconciliation

**Specification version:** 1.3.0  
**Date:** 2026-12-13  
**Status:** Proposed incremental Codex implementation specification  
**Environment:** Linux; separate GitHub repositories `mdr-fastmcp` and `proxy-fastmcp`  
**Readiness at baseline:** PARTIALLY_OPERATIONAL (live sampled verification)

## 1. Mandate and immutable baselines

Implement a complete, evidence-backed Business Process inventory from the MDR corpus, then reconcile it with the Ecore repository. Close the outstanding diagram and metadata remediation findings in dependency order. This specification supplements, rather than replaces, the prior specifications. All previous requirements and regression IDs remain applicable unless explicitly superseded.

| Baseline | SHA-256 verified when preparing this specification |
|---|---|
| `proxy-remediation-v1.0.0.md` | `1ebbb98e10f3bf51a2584ca249500eb0377c8c989ccaeb5ff4755b5e1c1b4888` |
| `proxy-remediation-v1.1.0.md` | `f032d256d850ee7ebb7798d3b262a875601d2e21d8fb49d3aec7672b6609569e` |
| `proxy-remediation-v1.2.0.md` | `a7855d8a64d907ca5cfd023d660b3de608efc4d984f951a0cd5c7db3e737f838` |

Read all baselines in order; verify checksums in the actual checkouts. Preserve working trees, user changes, deployed capabilities and historic evidence references. Inspect implementation and tests before choosing technology. Do not stop at planning. Implement, test and document autonomously within each repository. Do not push, deploy publicly, alter permissions or change authoritative ISO source content without authorisation. Record blockers and decisions; proposed requirements here are project requirements, not normative ISO requirements. Software releases in each repository have independent semantic versions; do not force them to equal this specification version.

## 2. Observed compliance baseline — 13 December 2026

The latest ChatGPT connector refresh reconciled all 36 advertised tools with all 36 catalogue entries; the administrative reindex tool is no longer advertised. Both upstreams reported available. All 13 newly introduced diagram-related routes were successfully invoked in sampled black-box calls, including routes that truthfully returned unavailable or insufficient evidence. Earlier endpoint routing regression was no longer reproducible. Full internal regression, outage tests and reindex persistence are not independently verified.

| Measure | Observed |
|---|---:|
| Ecore objects | 258239 |
| Ecore edges | 777225 |
| Unresolved Ecore references | 200 (not classified) |
| MDR documents | 65 |
| Diagrams | 1124 |
| Sequence / activity / mixed | 769 / 202 / 73 |
| Structural / state / component / unknown | 24 / 9 / 6 / 41 |
| Domain UNKNOWN | 1124 |
| Syntax NOT_ASSESSED / UNSUPPORTED | 1123 / 1 |
| Original assets UNAVAILABLE | 1124 |
| Mapping records / approved / candidates | 0 / 0 / 0 |
| Assessed diagrams | 0 |

Inventory completeness was reported by the server; exhaustive independent pagination was not performed. The observed Ecore source revision is `iso20022-DemoBP-BT-2018`; MDR collection revision is `iso20022-mdr-part1-20261211`; MDR snapshot is `b152a324c9c4132ff4c153157facb5abb4fabf9b89604230a9e67564649895d2`. These are observations, not hard-coded production expectations.

The Direct Account Opening diagram (`mdr:diagram:v2:096a5b0d8a4f437cb5eee1f8da51ce69`) has two parsed actors and two messages, validates as PlantUML, and source-local comparison detects the narrative-only AccountManagementStatusReport. Its original image is unavailable. Cross-source resolution returned four unresolved elements, no candidates and `INSUFFICIENT_EVIDENCE`. The inventory validation status did not change after the sampled validation call. This may be correct for read-only validation; persistent batch validation is a separate governed operation.

## 3. Consolidated findings and corrective priorities

| Reference | Finding | Required action / owner |
|---|---|---|
| NCR-001,007,013 | Discovery and routing sampled pass | Retain regression coverage; proxy |
| NCR-002 | Exact message resolution sampled pass | Preserve four-component matching; proxy |
| NCR-003 | Document/section association scopes improved | Preserve scopes in every native and forwarded route; MDR/proxy |
| NCR-004,012 | PlantUML available, original assets unavailable, fidelity not assessed | Preserve original source links where licensed/available; MDR; proxy consumes |
| NCR-005 | Absolute Ecore filesystem identifiers observed previously | Public logical IDs and legacy aliases; proxy coordinating Ecore upstream |
| NCR-006,017 | Mapping registry exists but empty; candidate generation unresolved | Implement controlled candidate generation, approval and release compatibility; proxy |
| NCR-008,009 | Traversal schema and completeness semantics | Verify and complete prior corrective actions; proxy |
| NCR-010,011 | Persistent section and diagram IDs resolve in sample | Verify stable identity, alias safety and reindex behaviour; MDR/proxy |
| NCR-014 | Investment Funds 2025–2026 filename reported release `2002` | Fix release metadata before dependent mapping approval; MDR, P0 |
| NCR-015 | Diagram citation URLs relative | Supply absolute configured public evidence URLs; MDR, P1 |
| NCR-016 | All diagrams domain UNKNOWN | Evidence-backed domain and message-set assignment; MDR, P1 |
| OBS-001 | 200 Ecore unresolved references, no per-reference evidence | Obtain evidence or explicitly retain NOT_ASSESSABLE; proxy/Ecore |
| OBS-002–004 | Broad search distinctions, admin isolation and raw metadata scopes | Retest prior requirements; MDR/proxy |
| OBS-005 | Sample validation not reflected in coverage | Governed offline/admin batch assessment with revision-keyed results; MDR |
| NCR-018 (proposed) | No dedicated exhaustive Business Process inventory | Implement native process extraction, identity, retrieval and coverage; MDR, P1 |
| NCR-019 (proposed) | MDR Business Processes not reconciled with Ecore | Contextual candidate generation and governed mappings; proxy, P1 |

The likely year-regex defect is a hypothesis, not a verified code-level cause. Do not use the first four digits of ISO20022 as a year. Distinguish document publication date, maintenance cycle, message version, index snapshot and extraction version. Retain raw evidence and status `UNKNOWN` where the release is not established; filename-derived dates are candidates unless confirmed. Do not represent a 2025–2026 cycle as a single release year without evidence.

## 4. Repository ownership and mandatory execution sequence

| Responsibility | Owner |
|---|---|
| Documentary indexing, process/diagram extraction and classification, persistent MDR identity, native evidence and provenance | `mdr-fastmcp` |
| Source-local process hierarchy, activities, transactions, conditions and roles | `mdr-fastmcp` |
| Native validation, inventory, release metadata, evidence URL and asset handling | `mdr-fastmcp` |
| Namespaced forwarding, Ecore lookup, public identity adaptation, release-aware mapping registry, candidate generation and semantic reconciliation | `proxy-fastmcp` |
| Combined coverage, cross-source trace paths, integration and connector tests | `proxy-fastmcp` |

The proxy MUST NOT duplicate MDR Markdown extraction, database schema, parser, identity allocation or indexing. The MDR MUST NOT depend on Ecore or perform cross-source reconciliation. Existing Ecore service remains independent. If additional Ecore tools are necessary, identify a dependency blocker and propose an explicit upstream contract change; do not silently scrape its storage or alter its model.

```mermaid
flowchart TD
    A[Inspect repositories and baselines] --> B[MDR metadata and identity corrections]
    B --> C[Native Business Process extraction and inventory]
    C --> D[MDR contract and regression release gate]
    A --> E[Independent proxy security and traversal fixes]
    D --> F[Proxy consumes pinned MDR contract]
    E --> F
    F --> G[Ecore candidate resolution and governed mappings]
    G --> H[Cross-source coverage and trace tests]
    H --> I[Proxy release and ChatGPT refresh/retest]
```

Dependent proxy integration MUST wait for the verified upstream MDR contract and release gate. Independent proxy fixes can proceed in parallel. Each repository records its actual commit, contract version, software version and compatibility range. No source-dependent release approval using incorrect or unknown release metadata.

## 5. Business Process semantic model

Distinguish a documentary Business Process occurrence from a canonical concept, Ecore EObject, diagram node, use case, process group, activity, transaction, message transmission, scenario, actor and participant. A named use case is not automatically a BusinessProcess; a message name is not a process name. A process may be described in multiple sections/documents/releases with different scope and context. Do not conflate identically named processes (e.g. bank and investment account opening). Preserve source labels verbatim alongside a separate normalised label; no destructive title casing or punctuation replacement. Preserve contradictory evidence as separate assertions.

Classifications: `BUSINESS_PROCESS`, `PROCESS_GROUP`, `BUSINESS_ACTIVITY`, `BUSINESS_TRANSACTION`, `SCENARIO`, `USE_CASE_UNCLASSIFIED`, `OTHER`, `UNKNOWN`. Status: `DOCUMENTED`, `CANDIDATE`, `AMBIGUOUS`, `REJECTED`, `NOT_ASSESSED`. Scope: `IN_SCOPE`, `OUT_OF_SCOPE`, `CONTEXT_ONLY`, `MIXED`, `UNKNOWN`. Scope is relative to the documenting MDR, not ISO 20022 globally. Distinguish explicit textual statements from diagram-derived candidates, and evidence absence from negative assertions. A lexical match is never an equivalence assertion.

### 5.1 Native identity and revision

Extend the existing persistent MDR identity mechanism; use a source-owned opaque process occurrence ID (illustratively `mdr:businessprocess:v1:<opaque-id>`). Do not key by database row number, label alone, mutable section ordinal or physical checkout path. Reuse persistent document and section IDs; maintain an identity registry or equivalent stable resolution mechanism. Record occurrence ID, source document, process evidence locations, revision/content digest, extraction version and snapshot. Preserve identities across unchanged reindex, unrelated insertions and formatting changes; changed meaning creates a new content revision; ambiguous split/merge/rename requires explicit resolution rather than reassignment. Tombstones/aliases must not redirect to unrelated evidence. IDs distinguish occurrences; cross-document grouping is a separate evidence-backed relationship.

### 5.2 Process record contract (illustrative)

```json
{
  "business_process_id": "mdr:businessprocess:v1:example",
  "process_revision": "content-digest",
  "source_name": "Account opening",
  "name": "Account Opening",
  "classification": "BUSINESS_PROCESS",
  "classification_status": "DOCUMENTED",
  "scope_status": "IN_SCOPE",
  "definition": null,
  "trigger": null,
  "preconditions": [],
  "postconditions": [],
  "roles": [],
  "evidence": [{
    "document_id": "mdr:document:v2:example",
    "section_id": "mdr:section:v2:example",
    "diagram_id": "mdr:diagram:v2:example",
    "method": "business_process_overview_use_case",
    "assertion_status": "SOURCE_DOCUMENTED",
    "locator": {"line_start": 1, "line_end": 5},
    "citation_url": "https://example.invalid/evidence"
  }],
  "field_status": {"definition": "NOT_DOCUMENTED_IN_EXAMINED_EVIDENCE"},
  "source_revision": "collection-revision",
  "publication_release": {"status": "UNKNOWN", "value": null},
  "snapshot_id": "snapshot-digest",
  "extraction_version": "version"
}
```

Placeholders are illustrative, not actual source values. Extend existing versioned schemas rather than introducing redundant envelopes. For each extracted field preserve exact source spans, source language, assertion method and confidence class. Distinguish missing, empty, unsupported, ambiguous and not assessed. Keep raw and normalised values. Definition, trigger, conditions and roles may have multiple scoped assertions. A process without a definition still belongs in inventory if supported by other evidence.

## 6. Exhaustive MDR extraction and inventory

Enumerate all indexed source documents using the native manifest, including zero-process documents and unreadable documents. Use snapshot-bound pagination, not top-N FTS queries. Reconcile document totals to manifest. Traverse Markdown headings with their hierarchy and tables, lists, labelled paragraphs and fenced PlantUML blocks. Reuse existing document/section/diagram services. Extract process names with evidence-specific rules in descending priority:

1. Explicit `<<BusinessProcess>>` stereotype, process definitions and explicit process headings.
2. Named process definition blocks (including Definition, Trigger, Pre-conditions, Post-conditions, Role tables/lists).
3. Overview use cases and nodes under BusinessProcess Description / Business Process Diagram where context supports classification.
4. Narrative references with explicit scope, including external/out-of-scope context.
5. Activities, generic use cases and transaction/scenario headings as candidates only unless corroborated.

Handle `BusinessProcess`, `BusinessProcesses`, spaced spellings, emphasis markup, numbered headings, multiline labels, alias declarations and non-uniform historical MDR formats. Do not globally classify every activity node or every diagram message label as a process. Use deterministic rules, parser versions and diagnostic logs; if an ML-assisted extractor is used, mark results as candidates and store method/version, inputs and evidence. Avoid hidden external calls or uploading source documents without authorisation.

Deduplicate repeated occurrences within a document only where same process context and evidence establish identity. Retain all supporting locations. Preserve duplicate source labels across distinct contexts. Maintain document-level inventory coverage: processed, no processes found after assessment, partially assessed, unsupported, failed, unassessed. Output raw occurrence count, documented count, candidate count, unique IDs, scope breakdown, classification breakdown, domain/document counts and missing-field counts with denominators. Do not report a global distinct concept count without governed identity mappings. `complete=true` concerns enumeration of a pinned snapshot, not semantic validity. Document error and cursor behaviour; reject stale cursor/snapshot or filter mismatch explicitly.

## 7. Source-local relationships and process detail

Extract typed documentary relationships only when supported by evidence: source-local containment/grouping, use-case include/extend, explicit decomposition, ordering, prerequisite, role involvement, activity/transaction association and scenario membership. Preserve original UML arrow direction, label and stereotype independently of interpreted predicate; flag suspicious or conflicting semantics rather than silently repairing source. Do not infer temporal order from arbitrary diagram position, heading order or undirected association. Preserve optional, alternate, repeated and parallel behaviour. A process may have multiple parents; graph traversal must handle cycles and multiple paths. Return edges with source/target IDs, raw relation, interpreted predicate, evidence and assertion status. Where no relationship is established, return unassessed/insufficient evidence rather than claiming none exists.

Extract Business Activities and Business Transactions from explicitly associated sections/tables and diagram/narrative evidence. Retain activity descriptions and initiating roles; distinguish sender/receiver from initiator and roles from actor labels. No implied role assignment solely from label similarity. Preserve definition/trigger/pre/post/roles at their actual scope, not inherited indiscriminately from an entire document.

## 8. Evidence-backed golden fixtures from live MDR investigation

These samples were discovered through the native MDR search/read interfaces. The 100-result limit means this is not a complete process inventory. Use persistent section/diagram resolution to locate fixtures; row IDs are observed historical locators, not stable keys. Compare raw labels with source; the labels below are readable normalisations. Scope `OUT_OF_SCOPE` must be retained where explicitly stated.

| MDR | Observed section | Expected documented names or qualified candidates |
|---|---:|---|
| Bank Account Management 2025–2026 | 7359 | Account opening; Account maintenance; Account closing; Account reporting; Bank Account Management as overview/group candidate |
| Cash Management 2024–2025 | 7720 | Transaction Management; Limit Management; Liquidity Management; Standing Order Management; Reservation Management; System Management |
| Factoring Services 2015 | 6985–6992 | Account Establishment; Event Notification; Party Registration Management; Guarantee Management; Assignment and Assignment Notification; Payment Reconciliation; Payment Negotiation (check individual scope and definition) |
| Cross-Border Transactions Currency Control Reporting | 8044–8049 | Contract Registration; Payment Processing; Correspondence; Debit Transaction Reporting; Credit Transaction Reporting; distinguish activity nodes Debit/Credit Entry from explicitly defined processes |
| Creditor Payment Activation Request | 8013 | Process payment request; Order payment request; Forwarding Payment request; Report; Report on Payment Request Status; Payment request technical validation; Payment Request Business Validation; Payment Confirm Data Verification; Accept payment request; Refuse payment request; Change payment request; Confirm payment request |
| Benchmark Reporting | 6958 | Benchmarks Data; Update Benchmarks Data; Cancel Benchmarks Data |
| Invoice Tax Report | 8766 | Tax Report process; Generate Invoice tax report is an activity candidate, not automatically separate process |
| Standing Settlement Instructions | 9359 | Create; Update; Delete; Share; retain each definition, trigger, pre/postconditions and role |
| Post Trade Matching | 9274, 9276, 9281 | Notification of Execution Process; Allocation Process; Confirmation/Matching/Affirmation Process; Local Matching; Central Matching; Order Process and Market-Side Confirmation Process explicitly out of scope |
| FX Post Trade Confirmation | 8352 | Trade matching process; Trade confirmation process; Execution, Trade capture and validations, Allocation explicitly out of scope |
| FX Post Trade Trade Capture | 8376 | Trade Capture and Validations; Execution and Allocation explicitly out of scope |
| Guarantees | 6923 | Application; Issuance; Confirmation; Demand Presentation; Termination; Advising is shown in overview; verify its definition/classification separately |
| CAPE casp | 7555–7559 | Financial Services; Administrative Services; System Services; Device Management (group/process ambiguity must be explicit) |
| CAPE caaa / catm | 7493 / 7589 | Payment Card Acceptance; Authorisation; Reversal; Capture; Terminal Management (classify using full context) |
| Other search candidates | 7334, 8815, 9859, 7091, 8186 | Information Request Process; Data Collection and Status Advice; Cancellation; Administrative Process; Case Management; require full evidence |

Do not freeze corpus counts or use this table as the inventory source. Tests should use captured source fixtures and independently enumerate the current corpus. Direct/Intermediary Investment Funds Account Opening remain regression examples for transactions/scenarios, not automatically standalone BusinessProcess instances. Include adversarial duplicate labels across Bank Account Management and Investment Funds.

## 9. Release metadata, business domains and diagram quality

Before mapping approvals, fix NCR-014: extract releases from trusted document metadata/title/explicit maintenance cycle; use anchored filename rules only as evidence with confidence. Test `ISO20022`, 2015_04_24, 2025_2026, March2026, undated files and conflicting evidence. Preserve previous bad values in migration diagnostics, not authoritative current fields. Use explicit cycle start/end or release label when available. Domain and message set are separate dimensions; a document can span domains. Use documented message-set classification and source metadata, with explicit candidate provenance for inferred assignments. Do not equate message business-area code with business domain without mapping evidence.

Fix NCR-015 by constructing absolute URLs from configured trusted public base and encoded persistent IDs. Preserve legacy links where feasible; reject arbitrary hosts and path escapes. Verify links at the configured deployment; no claim of external reachability from local tests alone. Batch validate all diagrams in a bounded sandbox with network/includes disabled as applicable. Persist assessment keyed by diagram revision, validator version and policy; invalidated assessments become stale after content change. Keep online read tools non-mutating. Report valid/invalid/unsupported/not-assessed separately. Investigate unknown/mixed classification without forcing a type. Original assets: recover source DOCX image provenance where available and authorised; do not fabricate missing original bytes. Distinguish original, converted and curated variants, and syntax, semantic and fidelity assessments.

## 10. Cross-source mapping and process reconciliation

Proxy consumes the released native MDR process contract and existing Ecore tools. Generate candidates by querying actual `BusinessProcess` classifier and context; inspect schema and references before traversal. Use exact raw names, controlled normalisation (including CamelCase splitting), document/message-set context, process hierarchy, linked transactions, participants, message identifiers and release evidence. Retrieve each candidate to verify type and source identity; never select the first search hit as identity. Preserve multiple candidates and explain ranking with evidence. Keep contextual and fuzzy matches distinct; no `owl:sameAs` from a name match. An MDR occurrence and an Ecore object are distinct resources even when they describe the same process. Predicates should express documented correspondence, narrower/broader coverage or other actual relation with explicit direction; use controlled predicate registry, not inferred equivalence.

Generate diagram candidates using parsed actors/messages and actual classifiers/features; distinguish Participant from BusinessRole, MessageDefinition from message name, MessageTransmission from diagram arrow. Resolve version-specific messages only by verified four-component identifiers or explicit contextual evidence. Preserve `ACCO` and other qualifiers as qualifiers, not message identifier components. Compare MDR narrative, derived PlantUML and model evidence; do not treat missing optional transmission as an error automatically. Retain findings and source scope. For the Direct Account Opening fixture, test that candidate generation examines available Ecore names and context and records why each candidate is accepted for review or rejected; do not require a match where release or evidence is inadequate.

### 10.1 Governed mapping lifecycle

Reuse registry v1.0.0 and existing schema where compatible. Store mapping ID, source occurrence/element ID and revision, target Ecore logical ID and revision, predicate, assertion type, candidate method, score/rationale, evidence references, release compatibility status, creator/reviewer, decision date, mapping version and supersession. Proposed lifecycle: CANDIDATE -> REVIEWED -> APPROVED or REJECTED; approved mappings become STALE on relevant revision changes until revalidated. No automatic approval of ambiguous or release-unknown matches. Explicit release compatibility must be assessed; different release dates do not automatically establish incompatibility or equivalence. Controlled batch generation is an offline/admin operation; no consumer reindex/mapping mutation tool. Support idempotent batch generation, dry-run, checkpoints and audit trail. Keep previous decisions and rejection reasons.

### 10.2 Coverage and traces

Report denominators for MDR process occurrences, Ecore BusinessProcess instances, assessed/unassessed, resolved candidates, approved mappings, ambiguous and explicitly unmatched after sufficient assessment. Distinguish missing documentary evidence from missing model counterpart and not assessable; no absence claims from truncated searches or unavailable sources. Use snapshot/release-specific denominators. Cross-source traces include typed explicit Ecore steps and approved mapping steps with provenance; candidates may be returned separately but never as definitive paths. Preserve direction, feature identity, limits, completeness, truncation, unresolved references and reason for stopping. Reuse existing graph path contract. Support process-to-transaction-to-message trace only when actual relationships exist.

## 11. Native release gate before proxy integration

MDR release gate requires: verified metadata correction; persistent process/section/diagram identity and historical resolution safety; full process inventory and snapshot reconciliation; native tools with versioned schemas and fixtures; explicit classification/scope/evidence; tests including unsupported and missing cases; migration/rollback and security notes. Export machine-readable contracts and inventory artefacts, pin commit/tag and compatible API range. Unknown/unsupported semantic extraction is allowed when reported; missing original assets remain explicit outstanding fidelity requirements. Do not mark full v1.2.0 compliance if those are missing. Dependent proxy integration cannot start against an unverified or incompatible MDR interface. Independent proxy corrections may continue.

## 12. Implementation work packages by repository

### 12.1 `mdr-fastmcp` — implement first

Implement sections 5–9, native inventory and source-local reconciliation. Tool names below are proposed; use consistent existing native conventions, document any justified alternatives. All consumer routes read-only. Return stable IDs and snapshot-aware envelopes, with explicit error/status contracts. Reuse existing section/diagram tools.

| Native tool | Inputs (illustrative) | Contract |
|---|---|---|
| `list_business_processes` | document_id, domain, classification, scope, cursor, limit, snapshot_id | Paginated process records; total, next_cursor, complete, errors, snapshot |
| `search_business_processes` | query plus same filters | Search raw/normalised labels and definitions; scoped ranking and evidence |
| `get_business_process` | business_process_id, optional revision | Full record with definition/conditions/roles, provenance and explicit status |
| `get_business_process_hierarchy` | business_process_id, direction, depth, limit | Typed source-local nodes/edges; cycles, candidate distinctions and bounds |
| `get_business_process_activities` | business_process_id, cursor, limit | Evidence-backed activities and initiating roles; scope and completeness |
| `get_business_process_transactions` | business_process_id, cursor, limit | Documented transactions/scenarios with classification and provenance |
| `get_business_process_inventory_summary` | optional snapshot_id | Counts by document/classification/scope/domain and assessment status |

Input and output JSON schemas MUST declare enums, range constraints, pagination semantics and status/error types. Support exact persistent ID lookup; do not treat legacy row ID as stable. Include diagram citations and source-local relationship records. Add internal/offline inventory rebuild and batch validation commands using actual repository conventions; no public write routes. Implement and run MDR13 tests and applicable previous tests; produce contract handoff and release gate evidence.

### 12.2 `proxy-fastmcp` — integrate after MDR gate

Perform independent discovery/security/traversal remediation as appropriate. Consume native MDR contract using adapters, preserve IDs, provenance, evidence URLs, source status, scopes, snapshot and errors. Expose native tools under `mdr_` prefix, without reimplementing extraction. Implement section 10 and extend existing coverage, resolution, diagram mapping and trace capabilities.

| Public tool | Responsibility |
|---|---|
| `mdr_list_business_processes` | Forward native list |
| `mdr_search_business_processes` | Forward native search |
| `mdr_get_business_process` | Forward native record retrieval |
| `mdr_get_business_process_hierarchy` | Forward source-local relationships |
| `mdr_get_business_process_activities` | Forward source-local activities |
| `mdr_get_business_process_transactions` | Forward documentary transactions |
| `mdr_get_business_process_inventory_summary` | Forward native summary |
| `resolve_business_process` | Return Ecore candidates and governed mapping status for MDR occurrence |
| `reconcile_business_process` | Compare process definitions, scope, roles, relationships and evidence across sources |
| `get_business_process_coverage` | Return population and assessed mapping coverage by revision/context |
| `get_business_process_trace` | Return bounded definitive process paths with approved cross-source edges only |

Illustrative inputs for resolution: persistent MDR process ID, optional source revision, maximum candidates and include-evidence flag. Return candidates, evidence, classifier, match method, source/target revisions, release compatibility, assertion status, completeness and diagnostics. Reconciliation returns source-local and cross-source findings separately. Coverage must preserve unassessed counts and denominator definitions. Trace must reuse existing path schema; document whether a wrapper or extension is simplest. Maintain legacy tools and `search`/`fetch` routing for process evidence; process search IDs must be fetchable or explicitly documented as non-evidence IDs with retrieval route. Test discovery, aliases, schema forwarding, security and failure isolation. Verify all applicable PRX13 and earlier regressions. Provide connector refresh instructions and actual tool inventory comparison; no administrative routes exposed to general consumers.

## 13. Acceptance scenarios

A. Bank Account Management: enumerate four overview processes with raw names and source context; do not conflate account opening with Investment Funds or the overview group. B. Standing Settlement Instructions: extract four named processes and their own definitions, triggers, conditions and roles; no indiscriminate inheritance. C. Creditor Payment Activation Request: preserve twelve stereotyped use cases, exact relation arrows and labels; flag contradictory extend directions for review. D. FX Confirmation and Capture: preserve explicit out-of-scope references separately and retain in-scope classifications. E. Factoring: reconcile overview list and individual headings, preserve distinct process occurrences and context. F. Investment Funds Direct diagram: retain two diagram messages, optional narrative-only status message, syntax/fidelity distinction and candidate mapping rationale. G. Same name across releases and documents: return distinct occurrences and multiple candidates; approve only evidence-backed release-aware mappings. H. Unsupported/empty document and upstream outage: report incompleteness, not zero-population success.

## 14. Additional regression tests

Run all applicable earlier tests, including 43 v1.1.0 and 68 v1.2.0 additions. Use actual source fixtures plus synthetic edge cases and live local integration. Separate mocked, native, proxy and ChatGPT tests. Record test ID, repository, commit, fixture/snapshot, expected/actual result, status, evidence and skip reason. No test is claimed executed by this specification.

### 14.1 `mdr-fastmcp`

| Test ID | Expected result |
|---|---|
| MDR13-001 | All documents enumerated against manifest including zero-process documents. |
| MDR13-002 | More than 100 records paginated with no omissions or duplicates. |
| MDR13-003 | Stale snapshot/cursor and filter mismatch rejected explicitly. |
| MDR13-004 | Unreadable or unsupported document makes assessment incomplete. |
| MDR13-005 | Spaced, unspaced, plural and emphasised process headings handled. |
| MDR13-006 | Twelve stereotyped payment activation use cases extracted with source spans. |
| MDR13-007 | Four bank account processes extracted with raw labels. |
| MDR13-008 | Six cash management nodes classified in overview context. |
| MDR13-009 | SSI four records retain distinct definitions, triggers, pre/postconditions and roles. |
| MDR13-010 | Factoring overview and headings reconciled without losing evidence. |
| MDR13-011 | FX out-of-scope process references retained and scoped. |
| MDR13-012 | Post Trade Matching local/central distinctions retained. |
| MDR13-013 | Invoice Tax Report activity node not promoted without evidence. |
| MDR13-014 | Direct/intermediary transaction scenario not silently classified as process. |
| MDR13-015 | CAPE grouping ambiguity represented explicitly. |
| MDR13-016 | Same name in separate documents remains distinct. |
| MDR13-017 | Repeated evidence in one context merged only with justification. |
| MDR13-018 | Raw labels/normalised labels preserved independently. |
| MDR13-019 | Table and list definitions/conditions correctly scoped. |
| MDR13-020 | Missing vs unassessed vs unsupported fields distinguished. |
| MDR13-021 | Include/extend direction and raw stereotypes preserved. |
| MDR13-022 | Undirected association not turned into ordering. |
| MDR13-023 | Cycles/multiple parents handled with bounded traversal. |
| MDR13-024 | Activities and initiating roles linked only by evidence. |
| MDR13-025 | Transactions and scenarios linked with distinct classification. |
| MDR13-026 | Process identity stable on unchanged reindex and unrelated insertion. |
| MDR13-027 | Changed definition yields distinguishable revision. |
| MDR13-028 | Ambiguous split/rename and historical ID reuse fail safely. |
| MDR13-029 | ISO20022 prefix not parsed as publication year. |
| MDR13-030 | Date ranges, dated/undated and conflicting releases correctly represented. |
| MDR13-031 | Domain assignments evidence-backed; unknown not fabricated. |
| MDR13-032 | Absolute citation URLs use configured base and encoded IDs. |
| MDR13-033 | Citation/path injection and untrusted destinations rejected. |
| MDR13-034 | Batch validation results keyed by diagram revision and validator version. |
| MDR13-035 | Stale validation result invalidated on change. |
| MDR13-036 | Unknown/mixed diagram types retained or refined with evidence. |
| MDR13-037 | Original asset unavailable and fidelity not assessed remain distinct. |
| MDR13-038 | Native consumer reads do not mutate index or assessments. |
| MDR13-039 | Inventory totals reconcile with JSON/CSV and source manifest. |
| MDR13-040 | Native schemas enforce enums, bounds, statuses and provenance. |

### 14.2 `proxy-fastmcp`

| Test ID | Expected result |
|---|---|
| PRX13-001 | Previous 36 consumer routes retained unless explicitly superseded. |
| PRX13-002 | New native process routes exposed under namespace. |
| PRX13-003 | Catalogue and actual discovery match per access profile. |
| PRX13-004 | Forwarded schemas preserve upstream enums/ranges/statuses. |
| PRX13-005 | Snapshot, cursor, totals and completeness forwarded unaltered. |
| PRX13-006 | Native process IDs and content revisions preserved. |
| PRX13-007 | Process evidence URL and source spans preserved. |
| PRX13-008 | Legacy IDs resolve safely or explicitly fail. |
| PRX13-009 | Proxy does not parse Markdown or use MDR physical database. |
| PRX13-010 | Ecore candidates verified as actual BusinessProcess instances. |
| PRX13-011 | CamelCase normalisation preserves original labels and match method. |
| PRX13-012 | Bank vs investment account opening not conflated. |
| PRX13-013 | Generic labels such as Report or Create remain contextual. |
| PRX13-014 | Candidate generation inspects context and records rationale. |
| PRX13-015 | Multiple equally supported candidates remain ambiguous. |
| PRX13-016 | Diagram actors not automatically equated to BusinessRoles. |
| PRX13-017 | Message version exactness preserved, absent 08 not mapped to 06. |
| PRX13-018 | Qualifiers such as ACCO not treated as message versions. |
| PRX13-019 | Unknown/incorrect release prevents approval. |
| PRX13-020 | Different releases require explicit compatibility evidence. |
| PRX13-021 | Mapping predicates distinguish correspondence from equivalence. |
| PRX13-022 | Candidate records never silently approved. |
| PRX13-023 | Batch candidate generation idempotent and auditable. |
| PRX13-024 | Rejected/superseded mappings preserved in history. |
| PRX13-025 | Changed source revision marks affected approved mapping stale. |
| PRX13-026 | Direct account opening narrative-only finding preserved. |
| PRX13-027 | Three-way findings distinguish diagram/narrative/model evidence. |
| PRX13-028 | Missing optional feature not automatically model violation. |
| PRX13-029 | Unassessed populations not counted as unmatched. |
| PRX13-030 | Coverage denominator definitions and snapshots explicit. |
| PRX13-031 | Truncated Ecore searches cannot establish absence. |
| PRX13-032 | Approved fixture mapping enables typed cross-source trace. |
| PRX13-033 | Candidate mapping excluded from definitive trace. |
| PRX13-034 | Path limits and completeness documented and enforced. |
| PRX13-035 | Ecore/MDR outage yields explicit partial/unavailable status. |
| PRX13-036 | No admin reindex or mapping writes on consumer surface. |
| PRX13-037 | Incompatible upstream contract blocks dependent integration safely. |
| PRX13-038 | Process evidence retrieval round-trips through documented route. |
| PRX13-039 | Golden fixtures reconcile with native inventory and Ecore evidence. |
| PRX13-040 | Connector refresh and live route verification distinguish catalogue from execution. |

## 15. Deliverables and release gates

MDR repository: versioned process/diagram contracts and schemas; complete inventory JSON/CSV/Markdown; document/process manifests and evidence references; metadata correction and migration report; batch validation results; source-local findings; native test report; ADRs; release notes and dependency handoff. Include an inventory of definitions, triggers, pre/postconditions, roles, classifications, scope and missing-field status. Proxy repository: versioned federation contract, capability catalogue, mapping registry and candidate generation report, review workflow, coverage report, trace fixtures, integration results, connector verification procedure and ADRs. Use existing repository conventions and actual execution commands. Preserve one authoritative source for each contract and artefact.

P0: no regression to legacy tools, exact resolution or federation; release metadata correct or explicitly unknown; identity safety and access control verified. MDR gate: exhaustive snapshot inventory and native process contracts verified, migration and tests documented. Proxy gate: pinned MDR contract consumed, all new routes callable, candidate generation evidenced, no unapproved mappings asserted, at least one controlled approved fixture trace and live evidence-backed assessment with honest blockers. P2: broader process and diagram reconciliation, governed approval at scale, semantic coverage and original asset fidelity. Full compliance requires applicable previous release gates as well; missing source assets or unverified semantic relationships must remain explicit. Do not manufacture approval or change a gate to make it pass.

## 16. Codex execution instructions

**Session A — `mdr-fastmcp`:** Read all four baselines. Implement only native ownership work (sections 5–9 and 12.1), run all applicable previous tests and MDR13 tests, generate exhaustive process inventory, correct release metadata and produce versioned contract, regression evidence and release handoff. Do not modify proxy. Report original assets and other unavailable evidence explicitly. Stop dependent handoff if release gate fails, not safe independent diagnostic work.

**Session B — `proxy-fastmcp`:** Read all four baselines and the verified MDR contract handoff. Independent proxy fixes may proceed immediately, dependent integration only after upstream gate. Implement sections 10 and 12.2, governed candidate generation and reconciliation. Run all applicable prior tests and PRX13 tests; do not duplicate MDR logic or modify MDR. Report dependency defects to upstream with reproduction evidence. Verify live connector separately after refresh.

Final report: actual repositories/commits, versions, changes, test counts by level and evidence, inventory counts and denominators, NCR closure status, mapping population and approval state, all remaining blockers, deviations, owner-review decisions, exact reproducible Linux commands, migration/rollback and release readiness (`NOT_READY`, `PARTIALLY_OPERATIONAL`, `PROXY_READY`, `CONNECTOR_VERIFICATION_REQUIRED`, `END_TO_END_VERIFIED`). If connector testing unavailable, do not claim end-to-end verification. Do not stop at planning.

## 17. References and change history

Use authoritative installed-version specifications for MCP (https://modelcontextprotocol.io/specification/), ISO 20022 (https://www.iso20022.org/), UML (https://www.omg.org/spec/UML/), PlantUML (https://plantuml.com/), EMF (https://eclipse.dev/modeling/emf/), PROV-O (https://www.w3.org/TR/prov-o/), SHACL (https://www.w3.org/TR/shacl/) and SSSOM (https://mapping-commons.github.io/sssom/) where appropriate. Verify actual applicability and source versions locally. No automatic assertion of ISO conformance from this project specification.

| Version | Change |
|---|---|
| 1.0.0 | Original federation and diagnostic baseline |
| 1.1.0 | Original corrective compliance findings |
| 1.2.0 | Diagram inventory, persistent identity, repository-separated work packages |
| 1.3.0 | Business Process extraction and reconciliation; upstream-first gate; latest compliance observations, NCR-014–019, 80 supplementary regression tests |

Proposed decisions: process occurrence identity, classifications, tool names, NCR-018/019 numbering, candidate lifecycle and acceptance priorities. Repository separation and upstream-first dependency are established project direction. Full process inventory and implementation evidence are Codex deliverables, not results of the sampled ChatGPT investigation. No production changes were made in preparing this document.

**End of specification.**
