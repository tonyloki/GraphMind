# Evaluation protocol

See [results and uncertainty](../reports/benchmark-comparison.md) and [interpretation](../reports/evaluation-report.md). The native comparison tests retrieval and the default structured answer policy. It does not benchmark chat generation or paid APIs.

## Frozen inputs

**HotpotQA.** The [official dataset](https://hotpotqa.github.io/) provides independent questions, answers and supporting sentence annotations. [Selection code](../benchmarks/hotpot.py) visits the first 400 validation rows in the distractor configuration on the [Hugging Face mirror](https://huggingface.co/datasets/hotpotqa/hotpot_qa). It takes the first 50 eligible bridge questions, excluding yes/no answers. Each has two annotated articles and ten candidate articles. One supporting sentence explicitly mentions the other article's title and an annotated sentence in the latter contains the answer. Both directions cannot qualify simultaneously. Supporting sentence indices and retained text are checked. This is automated cross-checking of existing annotations, without a second human review.

Each passage includes the title and the first 800 characters of the combined title and text. Cases missing any supporting sentence after clipping are excluded. All 500 passages are pooled and shuffled. These choices favor short, extractive, explicit links and change the official task. The article mention is an independently checked reference connection. It is never inserted as a privileged graph edge. The graph extractor can miss it. [Questions](../benchmarks/hotpot50/questions.jsonl) · [Sources](../benchmarks/hotpot50/documents.jsonl) · [Attribution and CC BY-SA 4.0](../benchmarks/hotpot50/NOTICE.md).

**Controlled relationships.** The [earlier held-out split](../benchmarks/test-questions.jsonl) contributes 60 two-hop, 40 three-hop, ten conflict and ten missing cases, with all 140 documents. A separate SQLite procedure reconstructs the rendered fact table, follows the required predicates and checks answers and evidence. Labels are synthetic. Previous results for this split were already public. The separate dev files are excluded. No parameters are fitted on either evaluation set.

## Execution

[Native runner](../benchmarks/native.py) requires PostgreSQL, Neo4j and Qdrant. Use private disposable services with no production data. Export DATABASE_URL, NEO4J_URI, NEO4J_PASSWORD, QDRANT_URL and any required connection overrides in your shell. Use a new empty UUID workspace for each invocation. Keep EXTRACT_MODEL, GENERATE_MODEL, PLAN_MODEL and VERIFY_MODEL unset.

Run from the repository root in an activated environment with requirements.txt. PowerShell example

```powershell
$env:OMP_NUM_THREADS="2"
$env:MKL_NUM_THREADS="2"
$env:WORKSPACES=[guid]::NewGuid().ToString()
python -m benchmarks.native hotpot50 .cache/replay-hotpot50
$env:WORKSPACES=[guid]::NewGuid().ToString()
python -m benchmarks.native controlled .cache/replay-controlled
python -m benchmarks.report
```

The two native commands create exclusive output directories with config.json and raw.jsonl. They leave data in the disposable services for inspection. Remove only dedicated test volumes after inspection. The last command regenerates checked-in summaries and the chart from the published raw records. To render new runs, run `python -m benchmarks.report .cache` after both replay commands. To rebuild the external subset in an empty directory run `python -m benchmarks.hotpot .cache/new-input`. The upstream mirror may change. Use the checked-in snapshot for exact inputs.

Each passage is imported directly as one SQL chunk. This isolates retrieval from parsing time. The same embeddings, SQL postings and source-derived facts are available in each workspace. The runner checks Qdrant and Neo4j counts and compares extracted triples with the projected assertions before evaluation. Retrieval receives only workspace, question and mode. Gold references enter the scorer after the response. Modes rotate per case. All arms expose ten contexts and use identical generation and verification settings. Vector uses dense retrieval, hybrid adds BM25 and cross-encoding, and adaptive adds Neo4j expansion, decomposition, bridge search and path promotion. See [retrieval details](retrieval.md). The comparison cannot isolate the effect of Neo4j alone.

## Metrics

- Accuracy requires answered status and a final claim equal to the reference after trimming and case folding. A partial excerpt containing the answer earns no credit. A negative is correct only on explicit abstention. Multi-hop accuracy considers answerable cases only.
- Context precision at ten divides the number of distinct expected chunks in the result by ten. Recall divides by expected chunks. Missing cases without any gold source are excluded. Conflicting references can have known sources.
- Citation precision measures the fraction of unique cited chunks in the gold set, excluding cases with no citations. Citation recall measures coverage of gold chunks on answerable cases, including zero for empty results. Both are chunk metrics.
- Structural faithfulness measures the fraction of returned claims whose exact source spans match the frozen corpus and whose text is a direct quote or the endpoint of an ordered, continuous cited path. It is macro-averaged over responses with claims, including partial excerpts. It does not measure semantic entailment, relevance or answer completeness. No Ragas scores are substituted.
- Correct abstention measures explicit abstentions on negatives. The HotpotQA subset has none. Errors count as incorrect. Other metrics average available values. Wilson intervals cover binary accuracy only and assume independent observations, which is optimistic for repeated templates.
- P50 and nearest-rank P95 use wall time around the application answer call including retrieval, inference and verification, excluding indexing, scoring and HTTP. The encoder and reranker are warmed. Other checks shared the host, so timings describe this run only.
- Tokens count chat usage only. These runs make no chat calls. Local inference cost is unknown because compute and electricity were not metered. An unavailable price is reported as N/A.

The [previous Ragas smoke run](archive/reports/EVALUATION_REPORT.md) is separate. It covered a single development response and cannot substantiate a general faithfulness claim.
