# Feature completion matrix

Scope is the audited working tree. Filenames without a directory refer to graphmind/. Evidence codes link to the [verification report](test-and-verification-report.md). A fully verified row refers only to the behavior named in that row.

| Feature | Status | Source files | Verification report | Remaining work |
|---|---|---|---|---|
| TXT upload and processing | Fully implemented and verified | api.py, parser.py, worker.py | U, N, B | Maintain regression fixtures |
| Digital PDF, DOCX and CSV | Implemented but partially verified | parser.py, worker.py | U generated two-page PDF, body and table, quoted CSV | Complex layouts, malformed archives, CSV dialects, OCR |
| Chunking and provenance | Partially implemented | worker.py, db.py, reason.py | U page and offsets, B span round trips | Token-aware splitting, full normalized-to-original maps, historical revisions |
| Replace, re-index and delete | Implemented but partially verified | api.py, worker.py, index.py | U, N, B | Concurrent late writes, backup ledger, orphan reconciliation |
| PostgreSQL authority and row policies | Implemented but partially verified | db.py, setup.sh | N non-superuser scoped SQL, R restart | Migration role separate from runtime, point-in-time restore |
| SQLite alternative | Fully implemented and verified | db.py, reason.py | U reconnect and worker processing | Keep single-worker development scope |
| Jobs and recovery | Partially implemented | db.py, worker.py | U expired lease and parser failure | Per-batch manifests, backoff, durable cleanup queue |
| Neo4j graph | Implemented but partially verified | index.py, reason.py | N direct assertion query and paths | Constraints, indexes, broad workloads, recovery |
| In-process graph alternative | Fully implemented and verified | reason.py | U three-hop fixture | Keep development scope |
| Entity and relationship extraction | Partially implemented | models.py | U literal offsets, N typed facts | Evaluate optional extractor, polarity, temporal qualifiers and recall |
| Entity resolution | Partially implemented | models.py, index.py | N same identifier across documents and tenants | Authority namespace, alias candidates, calibrated ambiguity and reversible merges |
| Conflict handling | Partially implemented | joins.py | U conflicting supplier and location | Detect broader contradictions outside packed context |
| Sentence Transformers embeddings | Fully implemented and verified | models.py, worker.py | U, N, B local CPU weights | Pin revisions for production |
| Qdrant server vectors and filters | Implemented but partially verified | index.py, reason.py | N scoped counts, retrieval, purge | Server outage, profile upgrades and scale |
| Exact local cosine | Fully implemented and verified | reason.py | U SQLite path | No scalability claim |
| BM25 | Implemented but partially verified | db.py, worker.py, reason.py | N hybrid channels | Reference scorer parity, frequent-term memory and throughput |
| Rank fusion and duplicate suppression | Implemented but partially verified | reason.py | N, B real ranked hits | Measure overlapping chunk duplication and repeated independent support |
| Cross-encoder | Fully implemented and verified | models.py, reason.py | N finite scored hybrid hits, B | Tune relevance and latency on larger corpus |
| LangGraph orchestration | Implemented but partially verified | reason.py | U, N bounded expansion and branch modes | End-to-end budgets and provider recovery |
| Decomposition, relevance and rewriting | Partially implemented | reason.py | N bridge rewrites and reranking | Explicit dependency graph, evidence sufficiency grading, calibrated replanning |
| Two- and three-hop reasoning | Partially implemented | joins.py, reason.py | N, B, E direct and missing bridges | General predicate composition, same-chunk chains, independent reasoning labels |
| Generated claims and verifier | Partially implemented | models.py, reason.py | P, U unreachable provider | Independently validate entailment, repair and conflicts |
| Citation integrity and abstention | Implemented but partially verified | api.py, reason.py, joins.py | B, E exact spans and abstentions | Semantic precision and non-template negative cases |
| FastAPI and Next.js integration | Fully implemented and verified | api.py, web/next.config.mjs | B actual HTTP proxy and browser | Maintain CI coverage |
| Document management UI | Implemented but partially verified | web/app/page.tsx | B upload and deletion, U API replacement and re-index | Browser replacement and failed job recovery |
| Workspace management | Partially implemented | token.py, api.py, web/app/page.tsx | U administrative revoke, B login | Self-service provisioning, invitations, switching and rotation |
| Question UI and citations | Implemented but partially verified | web/app/page.tsx | B adaptive question and source | Multi-turn history and follow-up references |
| Graph and retrieval inspection | Partially implemented | reason.py, web/app/inspection.tsx | B relationship display and source | Full graph explorer, directional path explanations and filters |
| Evaluation dashboard | Partially implemented | web/app/inspection.tsx | B loaded real JSONL | Persist runs, comparison filters, uncertainty |
| Roles, expiry, revocation and isolation | Implemented but partially verified | api.py, db.py, token.py | U, N wrong tenant, same IDs, revoke | Expiry and in-flight mutation races, managed identity |
| Untrusted document handling | Partially implemented | parser.py, models.py, reason.py | U malformed file and rule rejection | Network-isolated parsing, adversarial evaluation and provider policy |
| Dataset and custom metrics | Partially implemented | examples/benchmark.jsonl, evaluate.py | E five cases, four modes | Held-out data, nDCG, human correctness, confidence intervals |
| Ragas integration | Implemented but partially verified | evaluate.py | Source inspection only | Execute against an approved judge and calibrate |
| Latency and cost | Partially implemented | evaluate.py, models.py | E real elapsed times, no chat costs measured | Price validation, retries, indexing and infrastructure |
| Docker Compose deployment | Blocked by environment | compose.yaml, Dockerfile, web/Dockerfile, setup.sh | D | Exercise clean volumes, startup and restart under Docker |
| Redis | Not implemented | compose.yaml, db.py | No Redis service or consumer. SQL jobs used | No Redis dependency in approved design |
| Community summaries and global synthesis | Not implemented | reason.py | No global branch | Deferred in design, evaluate demand first |
| Production operations | Partially implemented | compose.yaml, api.py, worker.py | R process restart, U failures | Readiness, telemetry, quotas, recovery exercises and release thresholds |
