# GraphMind | Logical database contract

Proposed design for review. Names describe application data, not executable migrations.

## PostgreSQL authority

W means workspace_id UUID. Prefix **every** tenant key, unique constraint and foreign key below with W, including join tables. IDs are UUIDs unless noted. Store timestamps in UTC, counters as bigint and hashes as algorithm-tagged digests. Require non-null values unless explicitly optional. Include created_at on durable records.

```mermaid
erDiagram
  WORKSPACE ||--o{ MEMBER : authorizes
  WORKSPACE ||--o{ DOCUMENT : owns
  DOCUMENT ||--o{ REVISION : versions
  REVISION ||--o{ BUILD : processes
  BUILD ||--o{ CHUNK : produces
  CHUNK ||--o{ SPAN : locates
  SPAN ||--o{ MENTION : grounds
  ENTITY o|--o{ MENTION : resolves
  BUILD ||--o{ ASSERTION : extracts
  ASSERTION ||--|{ SUPPORT : requires
  SPAN ||--o{ SUPPORT : supplies
  CHUNK ||--o{ POSTING : indexes
```

| Relation | Key after W | Fields and constraints |
|---|---|---|
| workspace | W alone | visibility_epoch, active_profile_id, provider_policy_id, state |
| member | issuer, subject | role, enabled. Resolve authenticated identity before tenant queries. |
| profile | profile_id | immutable pipeline digest, parser, tokenizer, ontology, embedding revision, dimension, distance, model and prompt revisions |
| document | doc_id | display_name, nullable active_build_id and desired_build_id, generation, nullable deleted_at, purge_state |
| revision | revision_id | doc_id, ordinal, private object key, media_type, bytes, original_digest. Unique (doc_id, ordinal). |
| build | build_id | doc_id, revision_id, generation, profile_id, status, canonical_text_digest, nullable failure_code. Unique (doc_id, generation). |
| text_segment | build_id, ordinal | canonical start, text, page or section and source locator map. Contiguous in canonical order. |
| chunk | chunk_id | build_id, ordinal, start_cp, end_cp, token_count, text_digest. Unique (build_id, ordinal). |
| span | span_id | build_id, chunk_id, start_cp, end_cp, quote_digest. Must lie inside chunk. |
| entity | entity_id | type, optional validated authority namespace and external ID. Unique validated namespace and ID pair. |
| mention | mention_id | build_id, span_id, normalized_alias, type, nullable entity_id, decision, score, resolver_revision |
| identity_support | mention_id, span_id | Evidence for the resolution decision. Maintain reverse index by span. Require all supporting builds active for a resolved link to participate in retrieval. |
| assertion | assertion_id | build_id, subject_mention_id, predicate, object_mention_id, polarity, optional validity bounds, extraction_revision, score |
| support | assertion_id, span_id | build_id, evidence_role. Require support before publication. |
| posting | term, chunk_id | build_id, positive term_frequency. Use exact normalized terms. |
| term_stat | profile_id, term | active chunk document frequency |
| corpus_stat | profile_id | active chunk count and summed token lengths |
| job | job_id | doc_id, optional build_id, kind, generation, stage, state, attempt, lease_token, lease_until, next_attempt, safe error code. Lease and error fields optional. |
| outbox | event_id | job_id, generation, target, operation, batch_key, manifest_digest, state, attempts, retry time. Unique (job_id, target, operation, batch_key). |
| manifest | build_id, target, batch_key | expected IDs or private manifest reference, digest, verified_at when complete |
| request_key | principal, route, key | request_digest, job_id, expires_at. Include target ID in route. |
| audit | event_id | actor ID, action, opaque target ID, outcome, request_id, timestamp. No document text. |
| deletion_ledger | doc_id, generation | Withdrawal time, nullable live purge completion time and backup expiry deadline. Replicate to a recovery store independent of database snapshots. |

Before purging identity evidence, invalidate affected links, clear their entity assignment and enqueue resolution against remaining active sources. Keep the mention searchable if its own source remains. An empty support set never permits traversal. Recovery must fail closed if the deletion ledger cannot be reconciled to the latest acknowledged withdrawals.

Use composite unique keys to enforce ownership along redundant links. For example (doc_id, revision_id) on revision anchors build, (doc_id, build_id) on build anchors both document pointers, and (build_id, mention_id) anchors assertion endpoints. Apply the same pattern to span, support and posting. Validate cross-row ranges, types and support in the publication transaction. Enforce 0 <= start < end. Offsets are half-open Unicode code points in immutable canonical text after normalization, never browser UTF-16 indices. Preserve original bytes and mapping even when whitespace changes. Split spans at page boundaries. Use null page for plain text.

Index active pointers, build by document and state, chunk by build and range, mention by alias/type and entity, both assertion endpoints, support by span, posting by build, and pending jobs/outbox by state and due time. Use forced RLS with read and write checks against authenticated transaction scope, non-owner roles without bypass, parameterized SQL and pooled-connection reset. A dispatcher may lease opaque job IDs across workspaces through a narrow privileged operation. Bind all subsequent reads to the leased workspace. Test default deny and pool reuse.

## Derived indexes

- **Qdrant** uses one collection per compatible embedding profile, deterministic UUID point per chunk, vector of validated dimension and payload W, doc_id, revision_id, build_id, profile_id, chunk_id. Index workspace and selective filter fields before loading. Require exact W and profile in every search and W plus build in cleanup. Store no passage text. Scope direct ID operations through the adapter and validate payloads. See [multitenancy](https://qdrant.tech/documentation/guides/multitenancy/).
- **Neo4j** uses Entity, Mention, Assertion, Span and Chunk nodes keyed by (W, ID) with uniqueness constraints. Mention links to Entity via RESOLVES_TO and Span via AT. Assertion links via SUBJECT and OBJECT to mentions and SUPPORTED_BY to spans. Span links to Chunk via IN_CHUNK. All non-entity nodes carry build_id. Set W on relationships and verify every endpoint and edge when writing and reading. Index entity ID and scoped build IDs. Use fixed, parameterized one-hop templates iteratively. One semantic hop crosses one assertion. No free-form Cypher.
- Keep assertions source-specific even for identical triples. Return only IDs from projections. Resolve aliases and labels from active mentions in SQL. Never traverse onward from an unvalidated candidate. Retain contradictory evidence separately. Remove orphan entities only after checking other live and staged references under lock.

## Lifecycle transactions

1. Lock document for mutations, increment generation and set desired build. Re-index reuses immutable revision, replacement creates a revision. Stage outputs under new IDs. Enqueue work with state changes in the same transaction.
2. Lock workspace then document for publication. Require current generation, desired build, compatible profile, no tombstone and verified required manifests. Subtract prior and add new per-build term deltas once, swap pointer, increment epoch and queue old-build cleanup atomically. Readers join through active_build_id and nondeleted document. For incompatible profiles stage the whole workspace and swap profile and pointers together after checking the complete generation manifest.
3. Delete under the same locks, subtract active statistics, clear both pointers, increment generation and epoch, tombstone, invalidate leases and enqueue purge. Also increment epoch on membership or policy changes. Drain outstanding writes and reconcile stale manifests. Erase projections, originals, mapped text, derived data, temporary artifacts and content-bearing job fields. Keep minimal opaque tombstone and purge receipt under retention policy. Prove absence before marking live purge complete. Backups expire separately. Replay a separately retained deletion ledger before restored data is readable.

[Pipeline semantics](TECHNICAL_SPECIFICATION.md) · [API](API_SPECIFICATION.md)
