# GraphMind implementation

The [design studies](docs/archive/architecture/system-architecture.md) describe the original target. This page describes the feature branch. See the [security review](docs/security.md) before choosing a deployment boundary.

```mermaid
flowchart TD
    UI[Next.js workspace] --> API[FastAPI membership and request limits]
    API --> DB[(PostgreSQL)]
    DB --> W[Ingestion worker]
    W --> P[Parse and chunk with offsets]
    P --> F[Extract assertions and mentions]
    P --> D[Encode]
    D --> V[(Qdrant)]
    F --> N[(Neo4j)]
    F --> DB
    API --> L[LangGraph plan and retrieve]
    L --> V
    L --> B[SQL BM25 and active-build filter]
    B --> DB
    L --> X[Bounded neighborhood lookup]
    X --> N
    X --> R[Fusion and optional reranking]
    R --> A[Evidence paths and answer draft]
    A --> C[Verify live source spans and premises]
    C --> DB
    C --> T[Epoch and grant check, save turn]
    T --> UI
```

## Persistence and consistency

All application records use a workspace key. PostgreSQL enforces row policies. SQLite is a single-host development option. Documents point at an active build and revision. A durable job carries source bytes, lease and generation. Workers write projections and publish chunks and postings through SQL under a generation check. Readers discard foreign, inactive and stale hits. A projection can be ahead or behind SQL. See [recovery](docs/troubleshooting.md).

| Added table | Purpose |
|---|---|
| mentions | Source chunk, raw name, normalized key, aliases, type, neighborhood and entity key |
| identity_decisions | Ordered actor decisions with entity pair, source IDs and matching features |
| conversations | Owner, title, version, updated time and bounded reference summary |
| messages | Ordered user and assistant turns, timestamps and result JSON containing citation, document and retrieval details |
| evaluation_runs | Importing actor, run UUID, time and validated summary JSON |

Identifiers are shared across documents within one workspace. Free-text names begin with distinct document-revision keys. Admin approval connects them at read time. Rejection or rollback removes that link on replay. Multiple supporting assertions retain separate source spans. This avoids rewriting original names in the projections. Review scores are heuristics. Inspect both sources before approval.

## Retrieval and release

The planner matches query terms and years to observed predicates. Neo4j supplies scoped predicates and neighbors using fixed query text. SQL facts supply provenance and validate potential paths. The traversal caps depth at four, frontier at 24 and candidate paths at 120. The planner favors shorter paths then cross-document support. Competing paths can trigger conservative abstention. A year constraint is literal. No date interval inference is implied.

Vector uses dense candidates. Fusion adds BM25 with reciprocal rank fusion. Graph_raw adds expansion and path promotion. Graph adds cross-encoding. Adaptive also decomposes the question and searches bridge terms. Legacy hybrid retains its reranker. All modes check source evidence. The model-free fallback can return labeled excerpts.

Structured multi-hop answers require contiguous source spans, assertion membership, path adjacency and the correct terminal value. Configured generation can propose a terminal answer subject to exact agreement and an independent verifier call. Free prose is split into sentences and checked for identifiers, numbers, negation, relevance and model entailment. Verification does not establish the truth of a document. A response is buffered until checks finish.

## HTTP contract

Use a bearer token and prefix paths with `/v1/workspaces/{workspace_uuid}`. The running server publishes request schemas at `/openapi.json`. Dates on conversation records are Unix seconds.

| Method and relative path | Input and result |
|---|---|
| POST /documents | Editor or admin, multipart file and UUID Idempotency-Key. Returns 202 and job Location |
| PUT /documents/{id}/content, POST /documents/{id}/reindex, DELETE /documents/{id} | Supply fresh idempotency key and quoted generation in If-Match. Only admins delete documents |
| GET /jobs/{id}, GET /documents | Job state for writers, paginated documents for members |
| POST /answers | JSON with question and mode. Returns status, plan, evidence_paths, retrieval, claims, verification, citations and model_calls |
| GET /documents/{id}/revisions/{revision}/chunks/{chunk} | Read the current source using the citation offsets. Inactive revisions cannot be recovered here |
| GET or POST /conversations | Last 100 owned threads or create with optional title and return 201 |
| GET, PATCH or DELETE /conversations/{id} | Last 100 messages, set title, or remove own thread. DELETE with reset=true clears turns |
| POST /conversations/{id}/messages | Same payload as answers. Adds resolved_question and persists both turns |
| GET /entities | Admin review candidates with names, evidence, features and decision state |
| POST /entities/{pair_id}/{action} | Admin approve, reject, rollback or advice. Advice has no write authority |
| POST or GET /runs | Admin imports a benchmark summary. Members see the last 20 workspace summaries |

Example turn body

```json
{"question":"Where is the owner of the supplier of PART-7 based?","mode":"adaptive"}
```

Conversation context stores up to eight identifiers and references. Every turn retrieves again. Source withdrawal clears dependent threads. A version or workspace change during a turn returns 409. Missing or inaccessible resources can return 404. Invalid input returns 422, oversized or missing declared lengths 413 and quota exhaustion 429. Send a Content-Length even for zero-length POST requests.
