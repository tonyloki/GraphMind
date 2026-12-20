# GraphMind | Processing and reasoning specification

All numeric settings below are initial experiment parameters. Validate against the selected model limits and [evaluation plan](EVALUATION_STRATEGY.md). No provider, model ID or SDK version is assumed available.

## Provider boundary

Define internal typed ports for embedding batches of documents and queries, structured extraction, planning, pair scoring, claim generation, entailment classification and judging. Configure each role independently by deployment-owned provider, endpoint allowlist, exact model revision, secret reference, request limits, timeout, retry budget and permitted workspaces. Users cannot override endpoints. Store a redacted configuration digest with every build and run.

Before enabling a profile, verify package compatibility on Python 3.12, model license and artifacts, supported language, tokenization, context window, dimensions, normalization, query/document instructions and response schema with real inputs. Reject malformed, nonfinite, truncated or wrong-size outputs. Fail readiness for required roles. A fallback requires its own validated profile and explicit data policy. Never silently mix embedding spaces.

## Offline sequence

1. Stream upload to quarantine while hashing and bounding bytes. Verify type, scan and isolate parsing. Initially accept UTF-8 text and text-bearing PDF. Reject scanned-only documents with an explicit code until OCR and coordinate mapping pass review. Persist immutable original, page order, canonical text and source mapping.
2. Split on heading, paragraph and sentence boundaries. Start with 384 tokens and 48 overlap, clamped to encoder limits after prefixes. Split long sentences deterministically. Record offsets before adding any contextual header. Deduplicate overlapping mentions by canonical range, type and build. Emit stable chunk IDs from workspace, build and ordinal.
3. Tokenize for BM25 with a versioned analyzer that preserves identifiers and indexes normalized variants. Batch embeddings by token count. Stage postings and vector manifests. Validate all chunk digests. For the first vector-only deployment require just text and vector manifests. Introduce additional mandatory projections through a new profile.
4. For graph profiles, supply an approved type and predicate schema, bounded neighboring context and span IDs to an extractor. Require typed mentions with exact quotes and offsets, directional relations, polarity, dates when explicit and supporting spans. Verify source slices, allowed domain/range, direction and qualifiers. Reject unmatched quotes, invented endpoints and unsupported relations. Distinguish successful empty output from failed extraction. Quarantine invalid records and block incomplete builds pending retry or explicit review.
5. Resolve within W using validated external identifiers first. Otherwise block by compatible type and normalized alias, retrieve contextual embedding neighbors and score pairs using local context and distinguishing attributes. Reject incompatible identifiers. Auto-link only above a calibrated threshold and runner-up margin. Until calibrated, auto-link only verified IDs. Leave ambiguous mentions unresolved and searchable as text. Never equate names alone. Record decision inputs by evidence ID and resolver revision. No irreversible union. Correct a merge by rebuilding affected mentions and edges and switching affected builds together. Keep source-specific aliases, avoid dependencies on deleted descriptive text by requiring independently supported identity keys for durable shared links. Recheck dependent links on withdrawal and suppress any with missing support.
6. Write canonical records and projection tasks transactionally. Batch upsert with deterministic IDs, read back expected scoped IDs and metadata, verify manifest completeness and publish according to [database invariants](DATABASE_SCHEMA.md). Do not publish partial graph builds.

## Retrieval and adaptive control

```mermaid
flowchart TD
  S[Authorize and capture epoch] --> R{Mode}
  R -->|vector| D[Dense only]
  R -->|hybrid| H[Dense plus BM25]
  R -->|graph or adaptive| P[Validate subgoals]
  P --> B[Hybrid seeds and entity links]
  B --> X[Expand checked assertions]
  X --> F[Rank and check coverage]
  F -->|missing evidence and budget| B
  F -->|stop| K[Pack evidence]
  H --> K
  D --> K
  K --> A[Draft claims or abstain]
  A --> V[Verify support and visibility]
```

- **Vector** embeds the original question once, searches dense Qdrant and packs top active chunks. No decomposition, sparse scores, graph or reranker. Keep generator, verifier, corpus, evidence budget and response rules identical across arms.
- **Hybrid** retrieves top 40 dense and 40 lexical candidates. Compute BM25 over active workspace chunks with N chunks, df chunks containing term, frequency f, token length L and mean length M. Sum over distinct query terms: ln(1 + (N - df + 0.5)/(df + 0.5)) × f × (k1 + 1)/(f + k1 × (1 - b + b × L/M)). Start k1 = 1.2 and b = 0.75. Skip empty corpora. Join postings to active builds, use consistent statistics and cap statement time. Fuse by chunk ID using sum of 1/(60 + one-based rank) over lists containing it. Break ties by ID. Overfetch stale projection hits within a fixed cap, record exhaustion.
- **Graph** uses original-query hybrid seeds plus active alias matches. Expand at most eight seeds, ten neighbors per entity and three semantic hops with a 120-assertion total cap. Constrain predicate, direction, time and polarity. Check each full prefix including identity supports against SQL before expansion. Avoid repeated entities within a path. Rank paths by covered subgoals, then fewer hops, lower hub degree and stable IDs. Fuse the ordered unique supporting chunks as a third list. Preserve path membership when packing.
- **Adaptive** routes a simple lookup to hybrid. For compositional questions plan at most four acyclic subgoals with typed dependencies and expected answer types. Bind variables only to checked evidence. Run graph retrieval for ready goals. Replan once on missing links with new terms from verified spans. Stop on coverage, no new evidence, repeated state, two retrieval rounds, deadline or token limit. Reject plans containing tool names, store queries or privilege changes. Record goal IDs, decisions and evidence IDs, never private reasoning. Broad corpus summaries are out of scope for exhaustive claims.
- **Rerank** hybrid and graph candidates with a cross-encoder on query and passage pairs for up to 30 fused candidates. Include subgoal relevance for bridge passages. Remove overlapping duplicate spans and reserve space for every required hop and material conflicts before adding other results. Cap at eight chunks and the remaining generator input limit after reserving response tokens. If a complete chain cannot fit, abstain on that conclusion.

### Worked reasoning contract

For “Which city hosts the supplier of part P?”, bind the supplier from an explicit supplies relation in revision A and match that supplier's identity to a location statement in revision B. A registered office alone may not establish a manufacturing site. Preserve the question's intended relation, date and identity. Cite both sources for a derived answer. If two same-name suppliers remain plausible, report ambiguity.

## Verification and recovery

Generate atomic claim records with evidence IDs drawn from a closed list. Resolve quotes server-side, verify ranges and hashes, then classify each premise against cited spans as supported, contradicted or insufficient. Check numbers, dates, negation and units deterministically when possible. For derived claims require every premise and an approved operation such as identity join or numeric comparison. Verify the combined conclusion. Search the retrieved set for contrary evidence. Attribute conflicts explicitly with both sources. Remove unsupported claims and dependents, allow one bounded repair, then render only verified records. Reauthorize the entire evidence set before release. Never stream unchecked prose. Entailment is fallible and requires human calibration.

| Failure | Required behavior |
|---|---|
| Worker crash or ambiguous write | Recover expired lease, fence stale tokens, replay idempotent batch, compare manifests. Back off transient failures with jitter, dead-letter exhausted jobs and alert. |
| Projection unavailable | Explicit mode returns 503. Adaptive may use authorized hybrid or dense with degradation flags if sufficient for all claims. Never downgrade scope. |
| Reranker or planner unavailable | Adaptive may use fused order or hybrid and record the change. Strict modes requiring the missing role fail. |
| Authority, policy or verifier unavailable | Fail closed, return no generated answer. Distinguish service failure from insufficient evidence. |
| Purge failure or late upsert | Keep tombstone effective, retry cleanup, reconcile all target IDs and escalate overdue purges. |
| Queue overload or provider limits | Apply per-workspace admission limits, cancellation and deadlines. Retry only within the remaining budget. |
