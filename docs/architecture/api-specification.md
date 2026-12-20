# GraphMind | Proposed HTTP API v1

These are new application contracts for review. Examples illustrate wire format only. No endpoint has been deployed.

Base path `/v1/workspaces/{workspace_id}`. IDs are UUID strings. Require bearer authentication from a configured issuer, validated signature, audience and expiry, then live workspace membership for every call. Reader can query and inspect active sources. Editor adds ingestion, job reads and re-indexing. Admin adds deletion. Roles inherit lower permissions. Workspace provisioning is administrative and outside v1.

| Method and relative path | Minimum role | Input | Success |
|---|---|---|---|
| POST documents | Editor | multipart file and display_name | 202 job receipt |
| GET documents | Reader | cursor optional, limit 1–100 default 25 | 200 items of active document metadata and nullable next_cursor |
| GET documents/{d} | Reader | none | 200 active metadata with ETag |
| PUT documents/{d}/content | Editor | multipart replacement file | 202 job receipt, same document ID |
| POST documents/{d}/reindex | Editor | empty JSON object | 202 job receipt for current source under approved compatible profile |
| DELETE documents/{d} | Admin | none | 202 after visibility withdrawal, purge job receipt |
| GET jobs/{j} | Editor | none | 200 receipt plus stage, attempt, nullable error_code and updated_at |
| POST answers | Reader | JSON question and mode | 200 verified envelope or abstention |
| GET documents/{d}/revisions/{r}/chunks/{c} | Reader | optional start_cp and end_cp together | 200 authorized excerpt with locator and digest |

Metadata contains document_id, display_name, revision_id, build_id, generation and updated_at (UTC RFC 3339). Return a quoted generation ETag. Require If-Match for PUT, reindex and DELETE. Allow admin deletion of pending uploads using generation in job receipt. Reject overlapping replacements or reindexes with 409. Deletion supersedes any pending work. Use opaque signed cursors bound to workspace, epoch and sort order (document_id ascending). Restart pagination on epoch change.

Require Idempotency-Key (1–128 printable ASCII characters) on document mutations. Scope by authenticated actor, workspace, method and target. Compare a digest over normalized fields, precondition and file bytes. Replay the original receipt on identical retry after authorization and before checking current generation. Reserve the key atomically, reject different content or concurrent unfinished reservation with 409. Proposed replay window is 24 hours. Return Location pointing to job. Remove abandoned temporary uploads.

```json
{
  "job_id":"00000000-0000-4000-8000-000000000001",
  "document_id":"00000000-0000-4000-8000-000000000002",
  "generation":1,
  "kind":"ingest",
  "state":"queued"
}
```

Kinds are ingest, replace, reindex and purge. States progress from queued through running to succeeded, failed or superseded, with retry_wait returning to queued. A successful purge covers live stores. Backup expiry follows retention policy. A failed build never replaces a visible one.

## Answers

```json
{"question":"Which city hosts the supplier of part P?","mode":"adaptive"}
```

Require nonblank question up to 8,000 Unicode code points and mode in vector, hybrid, graph, adaptive. Reject unknown properties. No user-supplied filters, prompts, URLs for fetching, provider configuration or query language. Synchronous response with Cache-Control: no-store. Example of insufficient support follows.

```json
{
  "request_id":"00000000-0000-4000-8000-000000000003",
  "requested_mode":"adaptive",
  "executed_mode":"graph",
  "status":"abstained",
  "reason":"missing_bridge",
  "answer":null,
  "claims":[],
  "citations":[],
  "degradations":[]
}
```

| Field | Contract |
|---|---|
| status, reason | answered, partial or abstained. Nullable reason from missing_bridge, insufficient_evidence, ambiguous_entity, conflicting_sources or budget_exhausted. Require reason for partial and abstained. |
| executed_mode | Most capable retrieval path actually used, vector, hybrid or graph. Report any lost capabilities in degradations such as graph_unavailable or reranker_unavailable. |
| answer | Plain text rendered from ordered claims with citation markers. Null for abstention. |
| claims[] | Local unique id, text, kind (direct, derived or attributed), nonempty citation_ids and premise_ids referencing earlier claims. Derived claims require premises and citations covering each hop. |
| citations[] | Local id, document_id, revision_id, build_id, chunk_id, start_cp, end_cp, page (one-based or null), section (string or null), quote and quote_digest. All references must resolve. |
| excerpt | Return citation fields except local id. Default to entire chunk. Validate requested absolute half-open canonical range lies in that active chunk. Reject stale revisions or builds. |

## Error contract

Return JSON with error.code, safe error.message, error.retryable boolean and request_id. Do not echo source contents, storage paths or provider errors. Apply configured upload byte limits before buffering. Document asynchronous parsing failures in job.error_code, including no_extractable_text and invalid_source_map.

| HTTP | Meaning |
|---|---|
| 400 / 422 | Malformed request or invalid field/range |
| 401 / 403 / 404 | Missing or invalid authentication, insufficient role in known workspace, or hidden/missing workspace or resource |
| 409 / 412 / 428 | Conflict or changed epoch, stale precondition, missing precondition |
| 413 / 415 | Payload too large or unsupported media type |
| 429 / 503 / 504 | Quota exceeded, required dependency unavailable, deadline exceeded. Supply Retry-After when known. |
| 500 | Unexpected internal failure, correlate only by request ID |

Test authorization before resource-specific errors. Verify the future generated OpenAPI contract against these fixtures, including citation round trips, duplicate uploads, stale ETags and deletion races.
