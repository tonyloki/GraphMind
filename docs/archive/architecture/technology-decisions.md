# GraphMind | Research and architecture decisions

All decisions are **proposed**. References establish published techniques and documented capabilities. They do not establish GraphMind performance, compatibility or production readiness.

## ADR 01 · Choose local graph retrieval first

| Research approach | Mechanism | Implication for GraphMind |
|---|---|---|
| [Microsoft GraphRAG](https://arxiv.org/abs/2404.16130) and [implementation](https://github.com/microsoft/graphrag) | Hierarchical communities and reports for corpus-wide synthesis | Useful for broad themes. Summaries add regeneration and deletion dependencies. Defer until global questions justify them and every summary has a source manifest. |
| [LightRAG](https://arxiv.org/abs/2410.05779) | Dual-level retrieval of local entities and broader relations | Test entity and relation signals together without treating generated descriptions as proof. |
| [HippoRAG](https://arxiv.org/abs/2405.14831) | Personalized PageRank over an extracted graph | Consider diffusion if bounded paths miss distant evidence. Require scoped active subgraphs and reconstructable support before adoption. |
| [IRCoT](https://arxiv.org/abs/2212.10509) | Interleaves retrieval with intermediate reasoning | Re-query on missing evidence using validated facts. Limit rounds and measure additional calls. |

Select bounded assertion paths for explicit bridge questions. This limits recall on long paths but makes each hop inspectable. Revisit after measuring complete-chain recall and cost on the [evaluation suite](evaluation-strategy.md).

## ADR 02 · Construct a source-backed graph offline

The [Neo4j builder guide](https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html) describes extraction and resolution components and marks the feature experimental. Use its pipeline as a reference. Own the evidence schema and adapter contract so library changes cannot discard provenance. Prefer schema-constrained extraction for typed relations over unrestricted triples. Allow deterministic extractors for well-defined fields. Track missed out-of-schema relations during review.

[BLINK](https://arxiv.org/abs/1911.03814) separates scalable candidate retrieval from pairwise disambiguation. Adapt the pattern to a changing workspace inventory with an explicit unresolved outcome. An incorrect merge can create an entirely false path. Bias toward precision, preserve mentions and test reversible corrections. A fixed external knowledge base alone cannot represent private entities.

## ADR 03 · Separate dense, lexical and pairwise ranking

[Dense Passage Retrieval](https://arxiv.org/abs/2004.04906) motivates bi-encoder retrieval for semantic matches. [BM25](https://www.elastic.co/docs/reference/elasticsearch/index-settings/similarity) adds term-frequency saturation and length normalization for lexical matches. Implement exact BM25 initially with SQL postings and workspace-local statistics to coordinate publication and erasure. This costs CPU for frequent terms. Compare with a reference scorer before scaling. PostgreSQL built-in text ranking is not presumed to implement BM25.

[Qdrant hybrid queries](https://qdrant.tech/documentation/concepts/hybrid-queries/) document rank fusion. Fuse in the application because SQL and graph results originate outside Qdrant. Rank fusion avoids score calibration but loses magnitude. Compare tuned score fusion on development data. If SQL misses latency targets, evaluate sparse indexes with equivalent analyzer, IDF isolation and deletion behavior. Use [Sentence Transformers retrieve and rerank](https://www.sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html) as the pattern for expensive joint pair scoring on a shortlist. Test missed bridges and added latency against fusion alone.

## ADR 04 · Keep one publication authority

Use [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), relational constraints and an outbox. Choose [Qdrant scoped payloads](https://qdrant.tech/documentation/guides/multitenancy/) and Neo4j as rebuildable projections. A single relational engine would reduce operations, but would remove the proposed specialized search and traversal components. Multiple stores introduce lag, duplicate writes and stale hits. Accept only with reconciliation, read-time validation and measured operational benefit. A workspace filter does not guarantee physical isolation.

## ADR 05 · Restrict online agency

Use [LangGraph workflows](https://docs.langchain.com/oss/python/langgraph/workflows-agents) for typed branching and bounded loops. Simple queries can follow deterministic paths. Open-ended tool use adds unpredictable cost and exposes unnecessary privileges to untrusted documents. Keep FastAPI as the sole application boundary and Next.js with TypeScript as a presentation client. A modular backend plus workers avoids separate network services per reasoning step. Reconsider service extraction only after measuring scaling bottlenecks.

## ADR 06 · Verify claims independently

[ALCE](https://aclanthology.org/2023.emnlp-main.398/) evaluates citation quality and [FActScore](https://arxiv.org/abs/2305.14251) decomposes text into atomic facts. Combine span integrity, per-premise support and conclusion checks. Correctly formatted citations alone cannot establish entailment. Automated judges can share generator biases, so use blinded human labels and measure false acceptance. Keep [Ragas](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) offline alongside custom graph and lifecycle metrics.

## ADR 07 · Keep providers and deployment replaceable

Adopt Python 3.12 as the first compatibility target. Use provider ports and approved configuration profiles instead of model-specific application logic. Require real capability probes and pin successful versions before integration. A model switch can require complete re-indexing. Use [Docker Compose](https://docs.docker.com/compose/how-tos/production/) for repeatable local services. Choose production hosting only after deciding geography, availability, licensed editions and restore objectives.

[Architecture](system-architecture.md) · [Implementation sequence](implementation-roadmap.md)
