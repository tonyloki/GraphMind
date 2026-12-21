# How GraphMind constructs the graph

Ingestion runs in the worker. Asking a question never creates assertions. PostgreSQL or local SQLite decides which revision and build readers can see.

```mermaid
flowchart LR
  A[Upload] --> J[Leased SQL job]
  J --> P[Isolated parser]
  P --> C[Page-local chunks]
  C --> E[Explicit fact rules]
  C -. optional .-> L[Extraction provider]
  L --> F[Source-bound facts]
  E --> F
  C --> V[Sentence Transformer]
  V --> Q[(Qdrant)]
  F --> G[(Neo4j)]
  C --> S[SQL chunks and BM25 postings]
  F --> M[Mentions and review records]
  G --> B[Publish active build]
  Q --> B
  M --> B
  S --> B
```

## From bytes to offsets

The API accepts up to 20,000,000 bytes per file. [parser.py](../graphmind/parser.py) runs under an isolated Python interpreter with a restricted environment and a 50-second subprocess timeout. Linux also sets address-space and CPU limits. This is not a complete sandbox.

| Format | Text representation |
|---|---|
| TXT | UTF-8 with optional BOM |
| PDF | Strict pypdf reader, text per page, encrypted files and more than 2,000 pages rejected. No OCR |
| DOCX | python-docx paragraphs and tab-separated table cells in body order. At most 2,000 archive members and 40 MB declared uncompressed size |
| CSV | Strict UTF-8 CSV, nonempty unique headers, fixed-width rows rendered with row numbers and named fields |

Empty text, NUL characters and more than five million extracted characters fail parsing. [split_pages](../graphmind/worker.py) uses windows of at most 800 Unicode code points with 90 characters of overlap. If possible, it cuts after the last sentence boundary or newline in the second half. Windows stay on the same page. PDF page numbers start at one. Global offsets count a single separator between extracted pages. They index canonical text with an exclusive end, not file bytes.

## Extraction and identity

[models.py](../graphmind/models.py) splits on sentence punctuation and newlines. Default extraction uses no language model. It recognizes explicit uppercase identifiers such as ORG-42, short lowercase predicates between identifiers, pipe-separated triples, selected named relations and narrowly worded contract expirations. A leading or trailing year may qualify the assertion. Certain negative, speculative and instructional words block a matched predicate. These rules miss implicit connections, coreference, complex negation and abbreviations.

EXTRACT_MODEL adds a Chat Completions request per chunk to a configured local or hosted provider. The requested output contains subject, predicate, object and a verbatim supporting sentence. At most 50 proposed facts are inspected per chunk. The quote must occur in the body and each nonempty field must appear in the quote within a 120-character field limit. The first matching occurrence supplies the offset. These checks do not prove semantic correctness. No hosted provider is assumed or required. The recorded benchmarks used rules only. Local model generation and verification tests do not validate model extraction.

[resolution.py](../graphmind/resolution.py) normalizes Unicode, case, punctuation, spaces and common company suffixes. Parenthetical aliases and acronym, spelling, token, embedding and predicate similarity contribute to review. Exact identifiers act as shared keys within a workspace. Other raw names start with distinct document and revision keys. Even an identical normalized name across documents needs review. The queue examines up to 250 candidate entities and returns at most 200 pairs. Known incompatible types and direct ownership or acquisition signals can block approval.

An administrator can approve, reject or roll back. RESOLVE_MODEL can give advice only. The latest decisions determine the read-time identity map. Original mentions and projected names remain unchanged. This preserves evidence and permits reversal. The review score is uncalibrated and the heuristic blockers are incomplete.

## Worked example

[ownership.txt](../examples/ownership.txt) contains `HOLD-9 owns ORG-42.`. For a chunk starting at zero, the rule emits `["HOLD-9","owns","ORG-42",0,19]`. The trailing newline, if present, is outside the assertion. A citation carries the workspace-scoped document, revision, build, chunk, page, global start and end, exact quote and its SHA-256 digest.

```mermaid
flowchart TB
  C["Chunk · ownership.txt"] -->|MENTIONS| H["Entity · HOLD-9"]
  C -->|MENTIONS| O["Entity · ORG-42"]
  A["Assertion · owns · [0,19)"] -->|SUBJECT| H
  A -->|OBJECT| O
  A -->|SUPPORTED_BY| C
```

[index.py](../graphmind/index.py) writes parameterized batches. Each assertion is keyed by workspace, chunk, local start and end, and predicate. Two proposed facts sharing this key can collide. Entity nodes use workspace and raw key. The traversal can walk backward from ORG-42 to its owner without reversing the source claim. With the other example files this connects the supplier to its owner's headquarters.

## Publication and failure

The worker encodes up to 64 chunks per batch with the configured Sentence Transformer, stores vectors in SQL and optionally projects them into a profile-specific Qdrant collection with cosine distance. SQL postings contain per-chunk term frequencies. Without external stores, local retrieval scans stored vectors and facts directly.

Before publishing, the worker checks the job lease and document generation under a workspace lock. It replaces old chunks and postings, persists mentions and advances the workspace epoch. Delete withdraws the build immediately and schedules cleanup. Temporary failures can retry after 15 seconds. Expired running leases can be reclaimed after an hour. Invalid input or three failed attempts can terminate a job. Cross-store operations are not atomic. See [repair procedures](troubleshooting.md).
