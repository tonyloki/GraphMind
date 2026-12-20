# GraphMind | Evaluation protocol

**No benchmarks have been run.** Primary question: does graph expansion improve correctly supported multi-hop answers over the strongest comparable non-graph pipeline at acceptable cost?

## Fixtures and labels

1. Build a versioned, licensed corpus of representative enterprise documents. Include exact identifiers, paraphrases, ambiguous names, temporal changes, contradictory sources, missing links, tables, distractors and irrelevant uploads. Include single-hop, two-hop, three-hop, comparison and unanswerable cases. Report broad synthesis separately as exploratory.
2. Use [HotpotQA](https://arxiv.org/abs/1809.09600) for supporting-fact and bridge tasks and [GraphRAG-Bench](https://arxiv.org/abs/2506.02404) as a domain reasoning reference. Check dataset rights, task fit and split integrity before use. Preserve original fact offsets through chunking. Public results cannot establish enterprise readiness.
3. Split by source family, near duplicates and connected entity groups where feasible. Keep versions together. Tune only on development data and freeze a hidden test set. Record unavoidable overlap and possible model contamination.
4. Each item stores case ID, workspace snapshot, question, answerability, acceptable answers and units, required atomic facts, alternative complete evidence sets, typed directed paths, essential identity links, forbidden conclusions and difficulty tags. Label canonical spans independently of chunk boundaries. Two reviewers label independently, resolve disagreements with a third and record agreement.
5. For a supplier-to-city fixture require both supply and location spans. Delete the sole supply document and expect abstention. Add an identical supplier name in another workspace and expect no change. Add independent same-workspace support and expect deletion of one source to preserve only the other citation.

## Controlled arms

| Arm | Change from prior arm |
|---|---|
| V | Dense-only conventional vector RAG |
| H | Add BM25 and reciprocal rank fusion |
| R | Add cross-encoder to H |
| G | Add checked graph expansion to R, keeping the same reranking budget |
| A | Add conditional decomposition and recovery to G |

H is an internal ablation with reranking disabled. Public hybrid corresponds to R. Also test lexical alone, dense with reranking and adaptive retrieval with graph disabled. Compare G against R for graph contribution and A against the graph-disabled adaptive control. Hold snapshot, chunking, embedding, generator, verification, context budget, hardware and concurrency constant. Report both fixed-budget and actual resource use. Disable silent fallback for controlled runs. Count errors and timeouts in the denominator.

## Metrics and denominators

| Stage | Measures |
|---|---|
| Ingestion | Source-map round-trip accuracy, parse failures by type, chunks per document, indexing throughput, time to visibility, cost per document and re-index lag |
| Graph | Mention span/type F1, pairwise entity-link precision and recall, false merges and splits, directed relation F1 including polarity, supported assertion fraction, stale edge count |
| Retrieval | Recall@k of required facts, MRR of first relevant chunk, nDCG@k on graded relevance, fraction with at least one complete gold chain in top k. Measure before and after packing at k = 5, 10, 20 where applicable. |
| Answer | Normalized exact match and token F1 where meaningful, rubric correctness for free text, supported answer rate, abstention precision and recall, coverage and error among answered cases |
| Citation | Valid active ranges / cited ranges, supporting claim–citation pairs / all pairs, fully supported claims / all factual claims, complete premise coverage, contradiction rate and verifier false accept rate |
| Operations | End-to-end and stage p50/p95/p99, calls, input/output tokens, GPU time, cost per successful supported answer, storage amplification, queue age and purge completion time |

A supported success requires a correct complete answer and a valid supporting set for every factual claim, including bridges. Divide by all answerable cases. Score unanswerables separately. For alternate evidence sets take the best fully consistent match, never mix incompatible chains. Count duplicate overlapping spans once. Mark zero denominators undefined and show sample counts. Inspect top-k losses separately from generation errors by running an oracle-context control.

Use [Ragas faithfulness, context precision and context recall](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) as secondary diagnostics. Pin metric implementation, judge, prompts and embedding versions. Map question, ordered context texts, response and human reference to the selected version's verified input schema. Separate abstentions and judge failures. Calibrate against blinded human review of both positive and negative cases. Never use the same verifier's acceptance as independent ground truth.

## Release procedure

- Freeze thresholds for minimum meaningful gain, single-hop noninferiority, cost and latency with owners before opening test labels. Estimate sample size from pilot variance. Run paired comparisons on the same cases, repeat stochastic runs and bootstrap by source family for 95% intervals. Report counts, uncertainty and slices. Withhold graph promotion if evidence is inconclusive.
- Block release on any observed cross-workspace disclosure, unauthorized model context, accepted invalid citation locator, deleted evidence after withdrawal, uncontrolled document-triggered action or broken restore invariant. Passing a finite suite cannot prove isolation.
- Exercise duplicate IDs and aliases across workspaces, pooled connections, stale indexes, unauthorized job reads, revocation mid-answer, hostile document instructions, malformed extraction, worker crashes at every publication step, repeated deletion and restore from pre-deletion backups. Inspect provider inputs as well as responses in an isolated test environment.
- Replay cold and warm workloads with concurrent uploads, large hubs, common terms and provider timeouts. Record corpus size, distribution, machine configuration, build digests, seeds, price assumptions, actual degradation and raw per-case scores in access-controlled artifacts. Compare against [roadmap gates](IMPLEMENTATION_ROADMAP.md).
