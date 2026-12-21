# GraphMind evaluation

## Scope

The [held-out run](../../../benchmarks/results/test/summary.json) compared 150 questions across five strategies. Its 750 unique case and mode pairs produced zero execution errors. The [development run](../../../benchmarks/results/dev/summary.json) covered 18 separate questions and 90 executions. Both summary files were recomputed from the raw rows and checked for equality.

The [questions](../../../benchmarks/test-questions.jsonl) contain 30 single-hop, 60 two-hop, 40 three-hop, 10 conflicting and 10 missing cases. There are 140 synthetic one-sentence documents. A separate SQL checker re-parses statements to verify labels, evidence IDs and reference paths without the application's answer generator. Human adjudication remains open. Different splits share grammar and entity conventions.

## Held-out results

Run 4ca50ae3-c36d-4c26-b0ac-c517f1371863 used sentence-transformers/all-MiniLM-L6-v2 and cross-encoder/ms-marco-MiniLM-L6-v2. The JSON version hashes both documents and cases.

| Metric | vector | fusion | graph_raw | graph | adaptive |
|---|---:|---:|---:|---:|---:|
| precision5 | 0.1814 | 0.2371 | 0.4143 | 0.4143 | 0.4143 |
| precision10 | 0.1029 | 0.13 | 0.2071 | 0.2071 | 0.2071 |
| recall5 | 0.494 | 0.6429 | 1.0 | 1.0 | 1.0 |
| recall10 | 0.5667 | 0.6893 | 1.0 | 1.0 | 1.0 |
| rr | 0.6147 | 0.9345 | 1.0 | 1.0 | 1.0 |
| ndcg10 | 0.4653 | 0.696 | 1.0 | 1.0 | 1.0 |
| path_correct | 0.2231 | 0.3462 | 1 | 1 | 1 |
| citation_precision | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| citation_recall | 0.2231 | 0.3462 | 1.0 | 1.0 | 1.0 |
| evidence_complete | 0.2231 | 0.3462 | 1 | 1 | 1 |
| n | 150 | 150 | 150 | 150 | 150 |
| accuracy | 0.3267 | 0.4333 | 1.0 | 1.0 | 1.0 |
| wilson95 | 0.2568 to 0.4052 | 0.3567 to 0.5133 | 0.975 to 1.0 | 0.975 to 1.0 | 0.975 to 1.0 |
| multi_accuracy | 0.01 | 0.15 | 1.0 | 1.0 | 1.0 |
| p50 | 0.1239 | 0.1278 | 0.3396 | 0.6531 | 0.7695 |
| p95 | 0.1796 | 0.1722 | 0.4698 | 0.9276 | 1.0215 |
| error_rate | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| abstention_precision | 0.1653 | 0.1905 | 1.0 | 1.0 | 1.0 |
| abstention_recall | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| tokens | 0 | 0 | 0 | 0 | 0 |
| cost | unpriced | unpriced | unpriced | unpriced | unpriced |

P50 and P95 are wall-clock seconds per query including cold starts. Wilson intervals describe binary accuracy and do not account for correlated questions. RR is averaged to obtain MRR. Retrieval metrics use records with gold evidence, including conflicts. Citation precision excludes rows with no citations. Completeness requires every gold chunk for answerable questions. Path correctness checks ordered chunk and predicate sequences. Correctness requires answered status, reference substring and complete citations, or abstention for a negative. Cost excludes local compute and is unknown. Tokens count chat calls only.

## Interpretation

All arms use the same structured answer composer and verification on retrieved candidates. Vector retrieves by dense score alone. Fusion adds lexical ranking. Graph_raw adds graph candidates and promotes complete paths. Graph adds a cross-encoder. Adaptive adds decomposition and bridge searches. Each exposes at most ten final chunks. Graph modes can inspect more candidates. Models run locally with SQLite, exact vectors and in-process graph lookup. The benchmark imports fixture chunks directly. Ingestion, network delays, external graph stores and LLM accuracy are outside this measurement.

In test-2, fusion returned the ownership assertion for FIRM-205 and missed its funder in the first ten passages. It abstained with recall@10 of 0.5. See the [raw rows](../../../benchmarks/results/test/raw.jsonl) and the failure lists in the summary. Graph search recovered both links. All graph arms saturated this controlled task. Reranking and adaptive retrieval increased median time without improving accuracy here. Repeated syntax, explicit IDs, simple qualifiers and exact predicate matching make this a narrow test of linkage. No open-domain or historical engine improvement can be inferred. This run preceded the additional conversation and configured generator fixes.

## Ragas coverage

Ragas 0.4.4 scored one saved development vector response, dev-1, with a local Qwen2.5-0.5B-Instruct Q4_K_M judge served by llama.cpp as local and MiniLM embeddings. [Initial output](../../../benchmarks/results/dev/ragas.jsonl) retains the context recall validation failure. Constraining classification output and allowing more response tokens yielded [a successful retry](../../../benchmarks/results/dev/ragas-context_recall.jsonl).

| Metric | Reference needed | One observation |
|---|---|---:|
| Context precision | yes | 0.6389 |
| Context recall | yes | 1.0000 |
| Faithfulness | no | 1.0000 |
| Answer relevancy | no | 0.5247 |
| Answer correctness | yes | 0.9133 |

These observations validate the adapter only. The small judge took several minutes for a single row on this CPU. No held-out Ragas aggregate was computed. Independent expert labels and a larger evaluator are needed before drawing quality conclusions.

## Reproduce

Use Python 3.12 with the CPU torch build and requirements-eval.txt. Use a new output directory on each run. Raw and judge files are exclusive-create. Run from the repository root.

```sh
python -m benchmarks.fixtures
python -m benchmarks.run dev .cache/replay-dev
python -m benchmarks.run test .cache/replay-test
python -m benchmarks.judge .cache/replay-dev 1
python -m benchmarks.judge .cache/replay-dev 1 context_recall
python -m benchmarks.judge .cache/replay-test 0
```

Set JUDGE_URL to an approved schema-capable Chat Completions endpoint, JUDGE_MODEL to its model alias, JUDGE_KEY if required, and JUDGE_EMBED_MODEL to the embedding model before running the judge. Zero means all rows. Preserve errors and separate inapplicable rows. Compare custom summaries by importing summary.json in the workspace. The dashboard does not aggregate the separate judge files.
