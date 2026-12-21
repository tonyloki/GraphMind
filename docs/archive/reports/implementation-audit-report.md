# GraphMind implementation audit

Reviewed 20 December 2026. Starting commit 55866f30c6aced05cebee2d61600f5b7a1e6decf. The findings below include the changes made during the audit.

**Verdict — 69% complete against the requested enterprise scope.** GraphMind can demonstrate real cross-document retrieval and bounded reasoning using PostgreSQL, Neo4j and Qdrant. It still requires general reasoning evaluation, reliability work and deployment validation before enterprise use. The percentage is an engineering estimate, separate from accuracy, coverage and pass rate.

## Scoring

Each requested subsystem contributes ten points. Scores of 1–3 indicate isolated components, 4–6 indicate substantial gaps in a working path, 7–8 indicate connected paths with material validation or breadth gaps, and 9–10 require close coverage of the requested behavior. The [matrix](feature-completion-matrix.md) explains the test scope and missing work per feature.

| Subsystem | Points | Main reason for deduction |
|---|---:|---|
| Ingestion and lifecycle | 8 | Limited source mapping, cleanup recovery and format breadth |
| Graph construction | 6 | Explicit identifiers, restricted ontology, limited conflict handling |
| Dense retrieval | 9 | Server scale, recovery and model migration remain untested |
| Sparse retrieval | 8 | Reference parity and high-frequency query performance |
| Fusion and reranking | 8 | Limited redundancy control and no ablation at scale |
| Agentic reasoning | 6 | Limited decomposition and evidence grading |
| Answer generation | 6 | Narrow deterministic proof rules and uncalibrated verifier |
| Frontend | 6 | Single-turn interaction, scoped graph display and file-based evaluation |
| Identity and security | 7 | Local issuer, incomplete containment and operational controls |
| Evaluation | 5 | Small synthetic fixture, no independent accuracy or cost study |
| **Total** | **69/100** | Equal subsystem weights |

## What the source actually does

1. FastAPI validates signed workspace roles against a live grant. Upload commands store original bytes in SQL and queue a job. A separate worker path parses, chunks, extracts, embeds and stages projection writes before publishing a new active build. SQL stores the source bytes, chunk text, vectors, extracted facts and term postings. The logical schema document includes additional tables that do not exist.
2. PostgreSQL enforces row policies under the tested non-superuser role. The app sets scope inside each transaction. SQLite uses explicit predicates and foreign keys. It has no PostgreSQL row policies. There is no Redis queue.
3. Qdrant returns workspace-filtered IDs. SQL rechecks eligibility. The local path computes exact dot products. Neo4j stores entities and assertions linked to supporting chunks. The server performs one-hop candidate selection per frontier. Python checks active source facts and composes expansion steps. With no Bolt URI Python scans SQL chunks instead.
4. BM25 uses per-workspace active lengths and postings. It materializes matching postings in application memory. Reciprocal rank fusion combines lists by chunk ID. A cross-encoder scores non-vector shortlists. The vector comparison uses the same downstream answer logic as other modes.
5. LangGraph controls planning, retrieval, repeated expansion, ranking and generation. Adaptive retrieval can search bridge identifiers again. There is no general evidence-sufficiency classifier or arbitrary reasoning planner. The reported hop count measures expansion rounds. Paths are candidate chunk sequences and may include incidental relationships. They are distinct from verified claim premises.
6. Closed joins operate on retrieved literal statements. A three-premise conclusion can be produced even in vector mode when all passages fit. Configured generation uses a closed citation set, numeric and ID checks and a verification call. Otherwise excerpts have partial status. Neither an exact quote nor a judge verdict guarantees a correct interpretation.

## Findings and changes

| Finding at baseline | Change made and observed outcome |
|---|---|
| Upload accepted TXT and PDF only | Added bounded DOCX body/table and header-based CSV normalization, API and UI support. Executed format tests. |
| Neo4j primarily linked mentions to chunks | Added scoped SUBJECT and OBJECT relationships and traversal through supported assertions. Verified a three-edge path against the server. Existing workspaces require a v2 rebuild. |
| A supplier-location example ran in every mode | Added compositional inverse relations, three-premise claims, explicit paths, bridge queries and a missing-middle test. Generality remains limited. |
| A direct question cited two irrelevant adjacent records | Narrowed direct location proof and stopped unrelated path promotion for that question form. Repeated the same benchmark. |
| PowerShell ignored variable names containing digits | Corrected the assignment parser for Neo4j settings. The backend still reads process variables directly. |
| Database outage could surface as an internal error | Added a safe 503 response for operational errors, worker retry on storage exceptions and an actual refused-connection test. |
| UI lacked inspection, role-aware controls, replacement and evaluation | Added graph relationship selection, source mapping, scores, path ranks, queries, replacements, member revocation and local evaluation summaries. |
| Evaluation reported literal answers and hash checks only | Added retrieved-passage recall, reciprocal rank, quote precision, chain and abstention flags, optional usage pricing and a repeatable fixture. |

## What prevents a completion claim

The fixture contains four passages and retrieval can include eight. It cannot establish graph superiority. The local language-model test used one synthetic positive example and the same weights for both roles. Full Compose and production recovery were not tested. Training, production load, network sandboxing, managed identity and broad semantic verification are outside the demonstrated evidence.

See [test records](test-and-verification-report.md), [configuration](../guides/environment-configuration-guide.md) and [ordered acceptance gates](remaining-work.md).
