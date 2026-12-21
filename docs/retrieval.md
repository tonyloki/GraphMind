# Retrieval and answer release

[reason.py](../graphmind/reason.py) builds a LangGraph workflow with planning, retrieval, conditional expansion, ranking and generation. The claim verifier reloads canonical SQL source text before releasing an answer.

| API mode | Candidate retrieval | Extra processing |
|---|---|---|
| vector | Dense only | Cosine ordering |
| fusion | Dense and BM25 | Reciprocal rank fusion |
| hybrid | Dense and BM25 | Fusion and cross-encoder |
| graph_raw | Dense, BM25 and neighbors | Fusion and complete-path promotion |
| graph | Same as graph_raw | Adds cross-encoding |
| adaptive | Same as graph | Adds subqueries and evidence-bound lexical rewrites |

The benchmark compares vector, hybrid and adaptive. All modes can join facts from their own retrieved candidates. Only graph modes request external neighbors. A vector comparison here measures candidate selection with the same answer policy.

1. Query the active workspace. Local dense scores are dot products of normalized vectors. Qdrant returns up to 80 scoped points before SQL filtering. Ranked input lists are capped at 40. BM25 uses active lengths, term frequencies and document frequencies with k1 of 1.2 and b of 0.75.
2. Fuse candidate ranks using reciprocal rank with a constant of 60. Adaptive planning uses at most three extra subqueries from simple splitting or PLAN_MODEL. It can issue three additional lexical searches from discovered bridge keys.
3. Graph modes discover up to 256 predicates, start with up to eight keys and expand through scoped Neo4j assertions or local facts. Frontier size is capped at 24, traversal depth at four and paths at 120. Fixed Cypher reads have a four-second timeout. SQL filters out stale hits.
4. Reranking modes use a cross-encoder on up to 30 question and chunk pairs. The planner searches the ranked pool plus available graph candidates. Up to two complete paths can promote passages in graph modes. At most ten chunks reach the final evidence window.
5. Exact premises, ordered edges and terminal values can yield a structured answer. Conflicts or gaps can lead to abstention. Without a structured proof or chat provider, matching excerpts are labeled partial. Configured generated claims require a separate verifier and live citation checks. Only supported claims are released.

The workflow handles constrained facts best. Predicate matching is lexical, partial results may contain irrelevant excerpts, and a matching quote alone cannot establish world knowledge. See [measured limitations](../reports/evaluation-report.md).
