# Where graph retrieval helped

**The observed benefit depends on extracting the right facts.** GraphMind solved the controlled identifier chains. On the natural-language benchmark, graph retrieval supplied no final passages and no mode produced a correct complete answer.

![Native comparison across the two tasks](comparison.svg)

[Full metrics and confidence intervals](benchmark-comparison.md) · [Evaluation protocol](../docs/evaluation.md) · [Raw runs](../benchmarks/results/)

## Natural-language bridge questions

Each arm ran 50 independent HotpotQA validation questions on the same 500 passages. Dense retrieval recalled 87% of gold passages at ten. Hybrid and adaptive both reached 95%. Average citation recall was 56% for dense and 66% for the other two. In every mode 49 responses were excerpts and one abstained. Accuracy was zero in all arms. The 95% Wilson interval for each accuracy is approximately 0–7.1%.

For example, case `5a8c7595554299585d9e36b6` requires linking a film role to Shirley Temple and then identifying a government position. Dense retrieved both source articles but cited only one. Hybrid and adaptive returned one relevant article in ten. No mode completed the join.

The rules emitted 22 assertions across 500 passages. A literal title mention in the reference evidence did not guarantee an extracted edge. No adaptive result included a graph-tagged passage. The faithfulness value of 1.0 reflects exact quotations on responses with claims. It cannot establish that the system answered the question. The subset contains no negatives.

## Explicit relationship chains

The same three modes ran 100 answerable multi-hop cases and 20 negatives on 140 one-fact documents. Dense solved one positive, hybrid solved none, and adaptive solved all 100. All modes correctly abstained on the 20 negatives. Hybrid always abstained, so citation precision and structural faithfulness are undefined for that arm.

In `test-2`, the question requires the owner of FIRM-205 and then the funder of that owner. Dense and hybrid each returned half the gold evidence. Adaptive retrieved both claims, cited both documents and returned LAB-100. The graph arm had a median latency of 0.894 seconds, versus 0.153 for dense and 0.629 for hybrid.

The identifier and predicate grammar is tightly aligned to the rule parser. Multiple cases reuse the same facts. This suite shows that traversal can recover missing links under those conditions. It cannot establish a general advantage for GraphRAG or a causal estimate for Neo4j in isolation. Adaptive also changes decomposition, rewrites and candidate promotion.

## Interpretation and next experiment

The runs had zero execution errors across 510 requests. No chat tokens were consumed. Local inference expense was unmetered. CPU contention from other validation tasks affects the latency distribution. The two suites measure different skills, so there is no pooled headline score.

A useful next experiment would freeze an untouched development and validation split, evaluate extraction recall on labeled bridges and hold the same generator constant while toggling only traversal. Report results by relation type and require independent semantic review. Preserve the current negative findings as a baseline.
