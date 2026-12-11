# Identity and provenance v1.0.0

The Ecore server builds graph IDs from resource URI plus an encoded explicit
XMI ID or EMF fragment. It builds 32-character evidence IDs from SHA-256 of
source revision plus graph ID; type evidence uses revision plus schema ID.
An XMI ID is only unique within its resource and release. The proxy retains
raw Ecore evidence IDs for legacy `fetch` and does not turn labels into IDs.

The deployed Ecore metamodel declares `MessageDefinitionIdentifier` with four
required string attributes: `businessArea`, `messageFunctionality`, `flavour`,
and `version`. The four dotted parts of an identifier such as
`pacs.008.001.08` correspond to those fields in that order. This is a schema
observation, not evidence that the deployed DemoBP repository contains every
message definition or version.

MDR search returns a current SQLite `section_id`, relative document path,
`source_revision`, and citation URL. The proxy encodes the first three as
UTF-8 JSON in unpadded URL-safe Base64 after `mdr:v1:`. The encoding is
reversible and avoids Ecore ID collisions. It is valid for the indexed state
that produced it. MDR reindexing deletes and reinserts changed document
sections, so a section ID may change without a revision string change. Fetch
checks all three fields and rejects a stale ID. Long-lived cross-reindex MDR
identity requires an upstream stable section key or persistent mapping; the
proxy does not claim that guarantee.

```mermaid
flowchart LR
  Raw[Raw evidence ID] -->|Ecore legacy| EF[Ecore fetch]
  Qualified[mdr:v1: encoded revision/path/section] --> D[Decode and validate]
  D --> RS[MDR read_section]
  RS --> V[Verify revision, path and section ID]
  V -->|match| F[Federated fetch]
  V -->|mismatch| S[Stale-ID error]
```

Source identity, resource identity, object identity, evidence identity,
concept identity and release identity remain distinct. A matching message
identifier in MDR text documents an identifier; it does not prove that an MDR
section and an Ecore object are the same entity. `resolve_identifier` returns
`EXACT` for verified source IDs, `NORMALISED` for a single documentary
message-ID match, `AMBIGUOUS` for multiple candidates, or explicit absence /
unavailability statuses. Candidate relationship assertions say what was
actually observed. No `owl:sameAs` or SSSOM mapping is emitted.

`fetch` preserves Ecore metadata and adds `source_id` and `authority`; MDR
metadata includes source ID, source record ID, revision, relative path and
message IDs. `get_provenance` exposes those fields. The proxy does not claim
to know a source-document release beyond the revision reported by that source.
