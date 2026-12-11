# ISO 20022 Federated MCP — Compliance Findings and Corrective Implementation Specification

**Document version:** 1.1.0  
**Date:** 2026-12-11  
**Baseline:** `proxy-remediation-v1.0.0.md`  
**Baseline SHA-256:** `1ebbb98e10f3bf51a2584ca249500eb0377c8c989ccaeb5ff4755b5e1c1b4888`  
**Execution environment:** Codex on Linux / Ubuntu  
**Status:** Proposed corrective-action specification  
**Observed release readiness:** PARTIALLY_OPERATIONAL

## 1. Mandate and baseline continuity

Execute the corrective implementation described here. Read `proxy-remediation-v1.0.0.md` first. It remains the original implementation baseline, including the legacy contract, P0/P1/P2 capability catalogue, architectural constraints, security requirements, regression inventory, ADR requirements and acceptance criteria. Do not overwrite it. This document supplements it with the results of live connector testing and supersedes only conflicting implementation guidance explicitly identified here. Document versions are not assumed to be software release versions.

Restore any remaining P0 gaps before expanding P1 semantic capabilities. Preserve working federated search, fetch and Ecore introspection/traversal. Do not reimplement working components without evidence of necessity. Complete discovery, corrective implementation, tests and documentation autonomously; do not stop at a plan. Preserve unrelated and uncommitted changes, use existing frameworks and repository conventions, and do not change authoritative source data to hide defects. Do not deploy to production, expose credentials, or change external connector configuration without authorisation. Ask only when an irreversible or security-sensitive decision cannot safely be made locally. Record decisions and deviations; do not mark proposed decisions as owner-approved.

If the baseline file is not already in the repository, locate the supplied copy; if unavailable, proceed with non-destructive diagnosis and record the missing baseline as a release blocker. Do not silently reconstruct or replace it.

## 2. Compliance assessment: observed state

Live black-box assessment through ChatGPT on 11 December 2026 at approximately 18:56 GMT. Earlier tests of the proxy had returned `Unknown tool` for all five legacy tools. The latest tests establish that this defect is no longer reproduced for the sampled calls. No direct access to the upstream implementations, deployment configuration, MCP Inspector, internal regression suite or outage behaviour was available in the assessment.

| Capability | Previous state | Current evidence | Assessment |
|---|---|---|---|
| Legacy discovery | Five advertised tools | Same five advertised | Pass, sampled |
| Legacy invocation | All failed | All five called successfully | Pass, sampled |
| Federated search | Unverified | Both sources return evidence | Pass, sampled |
| Federated fetch | Failed | Two Ecore and two MDR records resolved | Pass, sampled |
| Ecore introspection | Failed | BusinessTransaction classifier returned | Pass, sampled |
| Ecore traversal | Failed | Typed AccountOpening relationships returned | Pass, sampled |
| Source availability | Unavailable | Both sources reported available | Pass, healthy state only |
| P0 management capabilities | Not exposed | Still absent from connector inventory | NCR-001 |
| Version-exact identifier discovery | Unverified | Wrong version ranked first | NCR-002 |
| Section-level message associations | Unverified | Identical broad message lists on two sections | NCR-003 |
| MDR original diagram access | Unverified | Placeholder only in returned text | NCR-004 |
| Deployment-independent identity | Unverified | Absolute filesystem paths exposed | NCR-005 |
| Release-aware semantic mappings | Unverified | Different source revision labels; narrative correlation only | NCR-006 |

No percentage-based compliance score is assigned. A successful sampled call is not proof of exhaustive conformance. An attempted exhaustive fetch batch exceeded the assessment tool-call limit. Do not interpret this as an upstream service failure. The earlier root cause, all internal tests, outage recovery, identifier persistence and direct proxy tool inventory remain unverified.

### 2.1 Advertised connector contract

The following public tools remain visible and callable:

```text
search(query: string)
fetch(id: string)
describe_type(type_id: string)
search_elements(query: string, type_id?: string | null, limit?: integer)
get_neighborhood(element_id: string, direction?: string,
                 reference_types?: string[] | null, depth?: integer, limit?: integer)
```

Retain the observed original `search` results array of `{id,title,url}` and `fetch` response `{id,title,text,url,metadata?}`. Additional fields must not break existing consumers. Compare complete schemas and defaults with the baseline and actual upstream implementations.

### 2.2 Federated discovery and retrieval evidence

`search({"query":"AccountOpening"})` returned 20 records: 18 Ecore and two MDR. Both sources were marked available, with `partial: false`. This is evidence of successful healthy-state federation, not a measurement of total repository coverage.

| Source | Record | Evidence URL |
|---|---|---|
| Ecore | AccountOpening BusinessProcess | https://starlord.perdl.com:8443/evidence/262133ef2c781d90547805f6c33973f6 |
| Ecore | AccountOpening Code | https://starlord.perdl.com:8443/evidence/78009848666c7586a82b0fbe7bf85539 |
| MDR | Direct Account Opening | https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_InvestmentFunds_2025_2026_v2.md?section=1569 |
| MDR | Intermediary Account Opening | https://starlord.perdl.com:8446/mdr/ISO20022_MDRPart1_InvestmentFunds_2025_2026_v2.md?section=1570 |

All four sampled records were successfully fetched. The URLs above are observed evidence locators, not independently tested browser endpoints. Ecore metadata includes `source_id`, `source_revision`, `source_uri`, `fragment`, `authority`; MDR includes `source_id`, `source_record_id`, `source_revision`, `rel_path`, `msg_ids`, `authority`.

Observed MDR identifier format: `mdr:v1:<encoded-payload>`. The decoded Direct scenario payload contains:

```json
{
  "rel_path": "ISO20022_MDRPart1_InvestmentFunds_2025_2026_v2.md",
  "revision": "iso20022-mdr-part1-20261211",
  "section_id": 1569
}
```

Preserve this contract and previously issued IDs unless a compatible migration is explicitly implemented. Base64 encoding alone is neither authentication nor integrity protection.

### 2.3 Structural evidence

`describe_type({"type_id":"BusinessTransaction"})` returned the classifier `urn:iso:std:iso:20022:2013:ecore#BusinessTransaction`, its supertype and inherited features. Declared references:

| Reference | Target | Multiplicity | Containment | Ordered |
|---|---|---|---|---|
| businessProcessTrace | BusinessProcess | 1..1 | false | false |
| participant | Participant | 0..* | true | false |
| transmission | MessageTransmission | 0..* | true | true |
| messageTransportMode | MessageTransportMode | 1..1 | false | false |
| subTransaction | BusinessTransaction | 0..* | false | false |
| parentTransaction | BusinessTransaction | 0..1 | false | false |
| trace | MessageChoreography | 0..* | false | false |

Typed search for `AccountOpening` with `type_id=BusinessProcess` and `limit=2` returned two objects. The first has explicit XMI ID `_1w24UGrNEee9eYE-4rnOkw` and fragment `//@businessProcessCatalogue/@topLevelCatalogueEntry.454`. Its bounded neighbourhood (both directions, depth 1, limit 10) returned AccountManagement as includer and six transactions: Direct, Intermediary, Rejection - Direct - Scenario A/B, Rejection - Intermediary - Scenario A/B. The result reported `unresolved: []` and `truncated: true`. Do not interpret this bounded result as exhaustive.

Edges expose source/target, reference name, fully qualified `reference_type`, index and containment. Node records preserve explicit IDs, resource fragments and revisions. Test actual feature ownership and inverse semantics; do not infer temporal order from unordered references or from a graph index alone.

### 2.4 Negative-test evidence

| Input | Observed result |
|---|---|
| `fetch(id="mdr:v1:invalid")` | Explicit invalid MDR evidence identifier error |
| `describe_type(type_id="NonexistentClassifierXYZ")` | `found: false` with diagnostic information |
| `search(query="zzzzNonexistentXYZ123456789")` | Empty results; `partial: false`; both sources available |
| Bounded neighbourhood | Explicit `truncated: true` |

Retain the distinction between malformed input, not found, complete empty result, truncation and unavailable source.

## 3. Corrective-action register

Severity and priority are proposed engineering classifications, subject to evidence-based confirmation. An observed symptom is not necessarily a confirmed implementation root cause.

| NCR | Finding | Classification | Priority | Required closure |
|---|---|---|---|---|
| NCR-001 | Additional tools absent from ChatGPT discovery | Major, observed interface gap | P0 | Verify upstream/proxy inventory and externally visible tool contract |
| NCR-002 | Full message identifier query returns wrong version first | Major, observed precision defect | P0 | Structured exact resolution and explicit related-version semantics |
| NCR-003 | Broad identical MDR `msg_ids` in two sections | Major, observed metadata ambiguity; cause unverified | P0 | Explicit scope and evidence-backed section associations |
| NCR-004 | Embedded diagram represented by placeholder | Minor, observed evidence gap | P1 | Stable retrievable diagram evidence and provenance |
| NCR-005 | Physical filesystem paths appear in public responses | Minor, observed portability and information-exposure issue | P1; security review P0 | Logical identity and compatibility migration |
| NCR-006 | Ecore/MDR release correspondence not established | Major, observed release labels differ; mismatch not yet proven | P1; prevent false exact mappings P0 | Version-aware mapping and explicit uncertainty |

For every NCR, maintain a corrective-action record with observed evidence, reproduced result, root cause, severity, affected contracts, implementation references, tests, before/after evidence, residual risk and closure status. Use OPEN, REPRODUCED, IMPLEMENTED, VERIFIED_LOCAL, VERIFIED_PROXY, VERIFIED_CONNECTOR, BLOCKED or CLOSED as applicable. A local pass does not prove connector closure.

## 4. NCR-001 — Discovery, routing and management capabilities

### Observed evidence

Only `search`, `fetch`, `describe_type`, `search_elements`, `get_neighborhood` were advertised. `list_sources`, `list_capabilities`, `health_check` and proposed source-prefixed tools were not discoverable. The proxy may already implement them; stale connector metadata is only a hypothesis.

### Required corrective action

1. Inspect actual repositories, runtime versions, configured endpoints and deployment topology. Capture sanitised direct MCP `initialize`, `notifications/initialized`, `tools/list` (all pages) and representative `tools/call` results for Ecore, MDR and proxy. Use negotiated protocol/transport/session handling.
2. Compare those inventories to the five externally observed tool definitions. Trace registration, namespacing, discovery pagination, routing and proxy startup. Establish the actual cause before altering configuration.
3. Ensure each advertised tool has exactly one deterministic route, including compatibility aliases. Keep all five original names and schemas. Expose `list_sources`, `list_capabilities`, `health_check` and appropriate `ecore_`/`mdr_` namespaced upstream capabilities as prescribed by the baseline, deriving names from live upstream inventories. Do not invent missing upstream tools.
4. Management tools must expose source identity, authority scope, available capabilities, revision where known and differentiated liveness/readiness/source availability. Avoid revealing credentials or internal infrastructure. Capability inventory must agree with public discovery.
5. Implement dynamic discovery change notifications only when supported by the negotiated protocol and runtime; do not assume a notification refreshes ChatGPT. Document exact external refresh/reconnect/republication procedure, and mark connector verification pending if not executable locally.
6. Verify independent source failure in a disposable test deployment, including recovery. Preserve healthy-source results; never disguise failure as a successful empty search.

### Regression tests and closure

| Test | Expected outcome |
|---|---|
| R11-DISC-01 | Direct upstream and proxy inventories captured and compared |
| R11-DISC-02 | Every advertised tool has a callable route; unique names and deterministic aliases |
| R11-DISC-03 | Five legacy names, schemas and representative results preserved |
| R11-DISC-04 | All three P0 management tools executable with truthful status |
| R11-DISC-05 | Source-prefixed tools route to correct upstream; collisions prevented |
| R11-DISC-06 | Pagination, restart and registration timing preserve discovery consistency |
| R11-DISC-07 | Ecore-only, MDR-only, both-down and recovery states represented correctly |
| R11-DISC-08 | ChatGPT discovers and invokes intended tools after required refresh |

Close server-side remediation when DISC-01–07 pass with actual evidence. Close the connector-facing NCR only when DISC-08 is verified through ChatGPT or explicitly report CONNECTOR_VERIFICATION_REQUIRED.

## 5. NCR-002 — Version-exact MessageDefinitionIdentifier resolution

### Observed evidence

Query: `pacs.008.001.08`. The first result (ID `51f7638cd8fa267b3700353c8bb36109`) fetched as a MessageDefinitionIdentifier with `businessArea=pacs`, `messageFunctionality=008`, `flavour=001`, `version=06`. It therefore identifies `pacs.008.001.06`, not version 08. Other results were not exhaustively fetched. No conclusion is made about whether version 08 exists in the repository.

### Required corrective action

- Inspect the actual Ecore classifier, index and identifier construction; verify field semantics and canonical syntax against source values and applicable ISO 20022 rules. Preserve leading zeros and case rules. Do not hard-code the example as the only supported family.
- Recognise a full identifier as a structured query and match all four components. Build or repair an exact index and expose `resolve_identifier` as the P1 baseline contract, preferably alongside a backwards-compatible exact-first `search` behaviour.
- Distinguish full identifier, family identifier, incomplete identifier and free text. A full identifier must never silently resolve to another version. A related-version result in ordinary search must be labelled as related; if the legacy result schema cannot safely express this, return exact-only for full-ID queries or introduce a richer search tool, documenting the decision.
- Return explicit `EXACT`, `NOT_FOUND`, `AMBIGUOUS`, `UNAVAILABLE` and related-version distinctions. Preserve candidates and evidence without conflating documentary mentions with actual model definitions. If exact version is absent in an older release, do not substitute the newest available version.
- Deduplicate only identical evidence identities; preserve distinct release occurrences. Include source and release scope where known.

Proposed richer response (illustrative; values must come from live data):

```json
{
  "query": "pacs.008.001.08",
  "identifier_type": "message_definition_identifier",
  "status": "NOT_FOUND",
  "exact_matches": [],
  "related_versions": [],
  "partial": false,
  "source_status": {}
}
```

The example is a contract illustration, not a claim that version 08 is absent.

| Test | Expected outcome |
|---|---|
| R11-ID-01 | Reproduce wrong first hit and record underlying ranking/index cause |
| R11-ID-02 | Known populated full ID resolves all four components exactly |
| R11-ID-03 | `pacs.008.001.08` either returns exact v08 or explicit absence/unavailability, never v06 as exact |
| R11-ID-04 | Related versions separated and labelled; family search remains useful |
| R11-ID-05 | Leading zeros, malformed input and supported normalisation tested |
| R11-ID-06 | Same identifier across releases and duplicate candidates remain distinguishable |
| R11-ID-07 | Exact search-to-fetch round trip verifies components against source |

Close only when exact identity is demonstrably version-safe across representative message families and both accessible source types.

## 6. NCR-003 — MDR section-level message association

### Observed evidence

Direct and Intermediary Account Opening sections (1569, 1570) describe AccountOpeningInstruction, AccountManagementStatusReport and AccountDetailsConfirmation. Both return the same broad comma-separated `msg_ids` list covering multiple message families (`acmt`, `camt`, `reda`, `semt`, `sese`, `setr`). This appears document-scoped, but extraction/indexing behaviour has not been inspected. The three names in the narrative are not, by themselves, evidence of exact message versions.

### Required corrective action

Inspect ingestion, heading hierarchy, document/section inheritance, message table extraction and indexing. Preserve valid document-level associations; separate them from local section evidence. Do not erase useful broad metadata simply because it is unsuitable for section-level joins. Preserve legacy `msg_ids` during transition, explicitly marking its scope and deprecation if appropriate.

Proposed contract:

| Field | Semantics |
|---|---|
| `document_message_ids` | Identifiers supported at document scope |
| `section_message_ids` | Identifiers explicitly associated with this section |
| `referenced_messages` | Actual section narrative mentions, including names where IDs are absent |
| `resolved_message_ids` | Evidence-backed resolution to exact identifiers, including mapping/release status |
| `candidate_message_ids` | Potential but unresolved mappings, never promoted to exact assertions |

Use typed arrays in the richer contract, with evidence location, extraction method, scope, version status and provenance. Distinguish local text, section tables, images, ancestor headings and document-level metadata. A name-to-ID match requires independent evidence; if version is absent, return unresolved/family-level resolution rather than guessing. Preserve section hierarchy and source text unchanged. Rebuild affected indexes reproducibly, with versioned extraction metadata and safe rollback.

| Test | Expected outcome |
|---|---|
| R11-MDR-01 | Reproduce and determine actual scope of legacy `msg_ids` |
| R11-MDR-02 | Sections 1569 and 1570 yield the three supported narrative message names |
| R11-MDR-03 | Unrelated document-level IDs are not represented as local exact associations |
| R11-MDR-04 | Explicit IDs, name-only references, tables and inherited headings retain scope and evidence |
| R11-MDR-05 | Ambiguous message names and unknown versions remain unresolved/candidate |
| R11-MDR-06 | Document-level search and existing fetch clients continue to work |
| R11-MDR-07 | Index rebuild repeatable; source content and provenance preserved |

Close when section-level evidence is precise and the scope of every association is machine-actionable.

## 7. NCR-004 — Original MDR diagram evidence

### Observed evidence

Both fetched Account Opening sections end with `![](data:image/png;base64...)`. The returned content does not include a usable original image. Narrative reconstruction works, but direct visual validation is unavailable. Establish whether the placeholder originates in ingestion, proxy truncation, upstream sanitisation or connector presentation.

### Required corrective action

- Locate original source assets and verify that image extraction preserves bytes, media type, document revision, section and ordering. Do not manufacture unavailable original diagrams.
- Provide stable asset identity, source-document and section provenance, media type, size, digest and retrievable authorised resource URI. Prefer existing MCP resources or a bounded read-only asset tool where the client supports it; where not, provide an authenticated evidence URL or documented alternative. Do not require large inline base64 in standard text fetch.
- Preserve compatibility of section fetch; expose structured asset references and replacement Markdown links where supported. Distinguish original images from OCR, transcriptions, Mermaid reconstructions and other derived artefacts.
- Validate content types, asset size limits, access controls and path handling. Missing assets must be reported explicitly, not as successful retrieval.

| Test | Expected outcome |
|---|---|
| R11-ASSET-01 | Determine origin of placeholder and source asset availability |
| R11-ASSET-02 | Original Direct/Intermediary assets retrievable, if present, with verified byte digest |
| R11-ASSET-03 | Asset references resolve to correct document revision and section |
| R11-ASSET-04 | Missing/oversized/unauthorised/malformed asset requests safely rejected |
| R11-ASSET-05 | Text fetch remains compatible; derived diagrams labelled separately |
| R11-ASSET-06 | Client-supported retrieval method documented and exercised |

If original bytes are genuinely absent, record BLOCKED_SOURCE_ASSET rather than claim closure. P1 release may explicitly defer this capability with owner review; it must not be represented as implemented.

## 8. NCR-005 — Public resource identity and filesystem exposure

### Observed evidence

Ecore search, fetch and traversal include absolute Linux paths for source resources and object identities, including a deployment-local path ending in `models/DemoBP-BT-Dump.iso20022.xml.iso20022#_1w24UGrNEee9eYE-4rnOkw`. These expose implementation structure and risk changing identity upon redeployment. The evidence record ID is separate from the resource-qualified model ID.

### Required corrective action

- Inventory exposed identifiers in result objects, text, metadata, nested references, URLs, logs and errors. Determine whether physical paths are currently required by clients or merely an implementation detail. Do not treat the existence of a filesystem path as proof of credential leakage.
- Define stable logical resource identity, resource-scoped object identity and release-qualified evidence identity. Prefer existing governed URI conventions; do not invent an externally registered URN namespace. Preserve XMI IDs and EMF fragments. Never assume `xmi:id` is globally unique or stable across releases.
- Maintain a trusted logical-to-physical mapping internally. Provide compatibility resolution for already issued evidence and model IDs; do not expose physical paths in new public records. Validate and constrain legacy inputs to known resources, never arbitrary filesystem access.
- Distinguish identity stability under relocation from cross-release persistence. Document guarantees, migration aliases, collisions, escaping and rollback. Do not change authoritative Ecore/XMI content merely to achieve public identity.
- Review authentication, authorisation and error sanitisation. Test resource and evidence identifier attacks using disposable fixtures, not production filesystem probing.

| Test | Expected outcome |
|---|---|
| R11-URI-01 | Public responses use logical resource IDs; internal paths absent from new output |
| R11-URI-02 | Legacy fetch and traversal identifiers resolve through compatibility adapter |
| R11-URI-03 | Relocating identical fixture resources preserves public IDs |
| R11-URI-04 | Identical local XMI IDs in different resources do not collide |
| R11-URI-05 | Reserved characters and fragments round-trip safely |
| R11-URI-06 | Traversal/path escape, forged IDs and unauthorised access rejected |
| R11-URI-07 | Cross-release identity remains distinguishable; migration documented |

Close when public identity is deployment-independent and legacy compatibility is verified. Escalate any demonstrated access-control vulnerability to immediate P0 remediation.

## 9. NCR-006 — Release-aware semantic federation

### Observed evidence

Ecore revision label: `iso20022-DemoBP-BT-2018`. MDR index revision label: `iso20022-mdr-part1-20261211`. Retrieved MDR document: Investment Funds 2025–2026. Direct and Intermediary narratives closely correspond to the Ecore transaction definitions. This is evidence of textual correlation, not proof of same-release identity, identical message versions or formal normative authority. Index revision, publication release and underlying content version may be different concepts.

### Required corrective action

- Inventory actual source artefacts, their origin, publication date, business-domain release, repository release, ingestion/index revision and digest where known. Do not infer release correspondence solely from filenames or revision strings. Distinguish source claims of authority from independently verified authority.
- Define a governed mapping registry using stable source/target identities, separate release identifiers, mapping method, relationship type, assertion status, evidence references, mapping version and review status. Reuse existing infrastructure where possible. Consider PROV-O or SSSOM only where their semantics suit the assertion.
- Support exact version correspondence, explicit source mapping, deterministic identifier-based mapping, curated mapping, lexical/documentary correlation, ambiguity, unresolved and unavailable statuses. Do not use `owl:sameAs` for documentary correspondence or unverified equivalence.
- Implement `resolve_identifier`, `get_provenance`, `get_related_evidence` and `get_trace_path` according to baseline priorities and actual source support. For a cross-source path, preserve each directed, typed edge, declaring classifier/reference or mapping ID, evidence, release and assertion status. Preserve the distinction between direct Ecore references and proxy-generated mappings.
- Never promote lexical similarity to definitive traversal. Where exact release correspondence is unknown, emit explicit uncertainty; allow historical or candidate mappings separately. Bound recursion, handle cycles and multiple paths, distinguish truncation from no path.
- Ensure release and mapping scope constrain caches and results. Do not return evidence from a different release as exact without an explicit compatible mapping.

Illustrative mapping record (schema proposal, not live data):

```json
{
  "mapping_id": "<stable-id>",
  "source": {"source_id": "ecore", "object_id": "<id>", "release": "<release-or-null>"},
  "target": {"source_id": "mdr", "evidence_id": "<id>", "release": "<release-or-null>"},
  "relationship_type": "documents",
  "assertion_status": "CANDIDATE",
  "method": "narrative_correlation",
  "release_correspondence": "UNRESOLVED",
  "evidence_refs": [],
  "mapping_version": "<version>"
}
```

| Test | Expected outcome |
|---|---|
| R11-REL-01 | Source release and ingestion/index revisions differentiated |
| R11-REL-02 | Known exact mappings supported by stable identifiers and evidence |
| R11-REL-03 | Narrative-only correlation is not asserted as exact identity |
| R11-REL-04 | Different message versions cannot be silently equated |
| R11-REL-05 | Unknown release or unavailable source explicitly reported |
| R11-REL-06 | Cross-source path preserves each relationship and provenance |
| R11-REL-07 | Cycles, multiple paths and truncation handled deterministically |
| R11-REL-08 | Mapping updates, version-aware cache invalidation and rollback tested |

Close the P0 safety component when false exact assertions are prevented. Close the full P1 NCR when actual version-aware mappings and paths are demonstrated; document evidence gaps where sources cannot establish definitive correspondence.

## 10. Integrated acceptance scenario — Investment Funds Account Opening

Use the previously observed evidence as a repeatable integration fixture, not as hard-coded expected production data. Capture new live results and reconcile changes against source revisions. Verify typed relationships from AccountManagement to AccountOpening to six associated transactions, preserving graph direction and multiplicity. Independently fetch the MDR Direct and Intermediary sections. Compare their narratives and identify where exact identifiers or original assets provide additional evidence.

### Direct scenario (documentary reconstruction)

```mermaid
sequenceDiagram
    participant O as Account Owner
    participant S as Account Servicer
    O->>S: AccountOpeningInstruction
    opt Status reporting
        S-->>O: AccountManagementStatusReport (RECE or ACCP)
    end
    S-->>O: AccountDetailsConfirmation (ACCO)
```

| Activity | Initiator | Recipient | Message |
|---|---|---|---|
| Request account opening | Account Owner | Account Servicer | AccountOpeningInstruction |
| Report receipt or acceptance (optional) | Account Servicer | Account Owner | AccountManagementStatusReport |
| Confirm opening | Account Servicer | Account Owner | AccountDetailsConfirmation |

### Intermediary scenario (documentary reconstruction)

```mermaid
sequenceDiagram
    participant O as Account Owner
    participant I as Intermediary
    participant S as Account Servicer
    O->>I: AccountOpeningInstruction
    I->>S: AccountOpeningInstruction
    opt Intermediary status reporting
        I-->>O: AccountManagementStatusReport (RECE, ACCP or STNP)
    end
    opt Servicer status reporting
        S-->>I: AccountManagementStatusReport (RECE or ACCP)
    end
    S-->>I: AccountDetailsConfirmation (ACCO)
    I-->>O: AccountDetailsConfirmation
```

The intermediary diagram illustrates one intermediary, not the full permissible chain. The ordering of optional status reports relative to forwarding is illustrative where documentary evidence does not establish a strict order. These reconstructions are not proof of populated MessageTransmission references or exact message versions. Compare original diagrams if retrievable and revise only with evidence.

Integrated acceptance requires model object and reference evidence, documentary section evidence, message identifiers with explicit version status, section-local message associations, mapping assertion status, and completeness/truncation indicators. If the source lacks structured transmission links, report that gap rather than fabricate a definitive path. Validate the actual features `BusinessProcess.businessProcessTrace`, `BusinessTransaction.transmission`, `MessageTransmission.send`, `MessageTransmission.receive`, `MessageTransmission.derivation` before use. Preserve the wider baseline's business-area and transaction integrity tests.

## 11. Implementation sequence and release gates

```mermaid
flowchart TD
    A[Inspect baseline, repositories and current tests] --> B[Capture direct inventories and reproduce findings]
    B --> C[NCR-001 discovery and routing]
    B --> D[NCR-002 exact identity]
    B --> E[NCR-003 section scope]
    C --> F[P0 regression and degraded-operation tests]
    D --> F
    E --> F
    G[NCR-006 prevent false exact mappings] --> F
    B --> G
    F --> H[P0 local and proxy acceptance]
    H --> I[NCR-005 logical resource identities]
    H --> J[NCR-004 asset retrieval]
    I --> K[NCR-006 version-aware mapping and paths]
    J --> L[Integrated Account Opening acceptance]
    K --> L
    L --> M[Full regression, documentation and ADRs]
    M --> N[ChatGPT connector verification and final readiness]
```

Order work by actual dependency evidence; the diagram describes gates rather than mandatory serial execution. NCR-005 security review and NCR-006 false-exact prevention are P0 requirements even if full migrations and mapping capabilities are P1. Preserve original P2 coverage and repository integrity commitments; do not claim their completion merely because P0/P1 pass.

### P0 gate

- All original five tools remain callable and compatible; original baseline regression tests pass or any unresolved failure blocks readiness.
- Both upstreams and proxy verified independently; mandatory P0 management tools and intended namespaced capabilities visible at direct proxy; collision handling and source routing verified.
- Exact message identifier searches do not present a wrong version as exact; section-level associations are explicitly scoped.
- No false cross-release exact mappings; security review completed and any demonstrated access-control defects remediated.
- Independent upstream outage/recovery, bounded failures, source status and partial-result reporting verified in a safe environment.
- Search-to-fetch closure tested over all results in representative bounded searches, including both sources. Verify legacy IDs, metadata, source URLs and deterministic behaviour under unchanged source state.
- ChatGPT verification outstanding must be explicitly marked CONNECTOR_VERIFICATION_REQUIRED. No claim of full external compliance until verified.

### P1 gate

- Version-aware identifier resolution and provenance operational.
- Logical resource identities and backwards-compatible migration verified.
- Original diagram retrieval verified when available; unavailable source assets explicitly reported and any deferral reviewed.
- Cross-source mappings and definitive trace paths evidence-backed, bounded and release-aware.
- Integrated Account Opening case passes with explicit handling of missing links and ambiguity.

### P2 gate

Retain the baseline coverage analysis, related evidence, repository integrity and broader choreography reconstruction requirements. Record status and implement where supported by actual data without delaying correction of P0 defects. No silent omission of baseline obligations.

## 12. Regression execution and evidence discipline

Run existing test suites before and after changes. Retain baseline EC, PR, MDR, FED, SEM and OPS test identifiers; add all 43 R11 tests above as traceable cases or map them to equivalent existing tests. Use fixtures for adversarial inputs, upstream outages and resource relocation. Separately report mocked, live upstream, live proxy and live connector evidence. Never count skipped, blocked, unexecuted or mocked-only checks as end-to-end passes.

For each test record: test ID, NCR, baseline requirement, environment, software/source revisions, input, expected result, actual result, status, evidence file, timestamp and implementation reference. Redact credentials, tokens, unnecessary internal paths and personal information. Capture machine-readable results and sanitised MCP discovery transcripts. Keep tests reproducible. Use deterministic fixture identifiers rather than assuming all current production records remain unchanged.

For large search-to-fetch checks, batch calls within available service/client limits and record exact sample size and omissions. Verify all returned IDs in each bounded acceptance query; do not extrapolate to all repository objects.

## 13. Architecture and contract decisions

Extend the existing ADR register, retaining all earlier FED-ADR entries and their status. Record decisions for exact-versus-related identifier semantics, MDR metadata scope, image evidence, logical resource identity migration, release-aware mappings and connector discovery. Reuse existing numbering; do not introduce competing registries. Each ADR must include context, alternatives, rationale, consequences, compatibility, security and verification evidence. Explicitly distinguish owner-approved decisions from autonomous implementation choices.

The preferred architecture remains a federated semantic access layer, not a competing repository:

```mermaid
flowchart TD
    C[ChatGPT and other MCP clients] --> P[ISO 20022 federated proxy]
    P --> R[Deterministic capability registry]
    P --> S[Search and evidence resolution]
    P --> M[Release-aware mapping and trace service]
    R --> E[Ecore MCP]
    R --> D[MDR MCP]
    S --> E
    S --> D
    M --> E
    M --> D
    E --> X[Ecore metamodel and repository instances]
    D --> Y[MDR text and original assets]
```

Source authority remains scoped to respective artefacts. Mapping assertions are derived or curated unless explicitly sourced. Update tool schemas, evidence envelopes, mapping and path schemas and examples to match implementation. Do not advertise proposed fields or operations as operational until tested.

## 14. Deliverables and versioning

Preserve `proxy-remediation-v1.0.0.md` and this `proxy-remediation-v1.1.0.md`. Use repository documentation conventions and inspect existing versions before selecting versions for additional artefacts. Where equivalents already exist, update them incrementally rather than duplicating sources of truth.

Suggested outputs:

```text
proxy-remediation-v1.0.0.md          # unchanged original baseline
proxy-remediation-v1.1.0.md          # this consolidated compliance and corrective specification
proxy-compliance-evidence-v1.1.0.md  # actual before/after execution evidence and closure register
proxy-regression-results-v1.1.0.json
proxy-tool-inventory-v1.1.0.json
proxy-release-notes-v1.1.0.md
```

The separate evidence report is an execution output, not a duplicate remediation prompt. Include sanitised direct discovery and invocation fixtures, mapping/identity contracts, migration instructions, ADR updates, example diagrams and source alignment evidence in existing documentation locations. Provide exact Linux commands for startup, diagnostics, tests, index rebuild, rollback and connector refresh, derived from the discovered implementation. No invented paths or framework commands.

## 15. Final Codex execution report

Return a concise but auditable report containing:

1. Baseline verification and repository/software/source revisions.
2. Root cause and corrective changes for every NCR, with code/configuration references.
3. Before/after upstream, proxy and connector tool inventories, including any remaining discovery gap.
4. Test totals by status and verification layer, with evidence locations and explicit blocked/skipped reasons.
5. NCR closure matrix, P0/P1/P2 gate status and remaining risks.
6. Exact identifier and section-scoped metadata demonstrations, including negative cases.
7. Asset retrieval and logical identity migration results.
8. Release-aware mapping and integrated Account Opening evidence, with provenance and limitations.
9. Files changed, ADRs, autonomous decisions, compatibility implications and rollback procedure.
10. Required manual connector refresh or production approval, if any.

Assign readiness using the baseline vocabulary: NOT_READY, PARTIALLY_OPERATIONAL, PROXY_READY, CONNECTOR_VERIFICATION_REQUIRED or END_TO_END_VERIFIED. Scope any readiness claim to the verified release gate. Do not report END_TO_END_VERIFIED based only on local MCP tests. Do not declare a source evidence gap resolved by inference or by suppressing missing data.

## 16. References

Use the authoritative specifications relevant to the actual installed versions, as listed in v1.0.0. In particular consult the Model Context Protocol specification (https://modelcontextprotocol.io/specification/), ISO 20022 (https://www.iso20022.org/), Eclipse EMF (https://eclipse.dev/modeling/emf/), OMG XMI (https://www.omg.org/spec/XMI/), W3C PROV-O (https://www.w3.org/TR/prov-o/), RFC 3986 (https://www.rfc-editor.org/rfc/rfc3986), RFC 8141 (https://www.rfc-editor.org/rfc/rfc8141) and Semantic Versioning (https://semver.org/). Verify current version-specific requirements rather than assuming framework behaviour. The references are implementation research starting points, not evidence of completed compliance checks.

## 17. Change history and decisions requiring review

| Version | Change |
|---|---|
| 1.0.0 | Original diagnostic, remediation and federated architecture baseline |
| 1.1.0 | Consolidated live compliance assessment, six NCRs, corrective instructions, explicit test cases, staged closure gates and integrated acceptance scenario |

This increment proposes P0 treatment for version precision and section-scope correctness, P1 treatment for full logical identity and original asset retrieval, and P0 safeguards against false release equivalence. These are engineering prioritisation decisions, not formal owner approvals. The precise causes of absent connector tools, broad MDR associations and missing image bytes are unresolved. The release labels are observed but their semantic alignment is not established. Exact implementation schemas, migration strategy and source authority verification must be derived from repository inspection.

**Begin now. Read the original baseline, reproduce the observations, implement incremental corrective actions, execute tests and produce the final evidence report. Do not stop at planning.**
