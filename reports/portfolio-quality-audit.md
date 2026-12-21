# Portfolio quality audit

## Delivered

- Native comparison using the same passages, embeddings and answer policy in all arms. The [benchmark report](benchmark-comparison.md) links every score to raw records and configuration. The [analysis](evaluation-report.md) includes a natural-language failure alongside a controlled success.
- [Graph construction](../docs/graph-construction.md) follows a source sentence through parsing, offsets, mention resolution, assertion storage and publication. [Architecture](../ARCHITECTURE.md) lists the HTTP contract.
- The shared launcher generates credentials once, checks dependencies and ports, and probes storage. Repeat initialization skips matching row policies. The dashboard accepts hybrid results. Six [real Chrome captures](../docs/images/) cover the workspace, answer, evidence, dashboard and withdrawal.
- [Current guides](../docs/README.md) and [historical evidence](../docs/archive/index.md) are separated. The branch is based on the previous advanced implementation. The default branch was preserved.

## Unresolved issues

| Area | Evidence and next action |
|---|---|
| Open-domain reasoning | Zero complete answers on this HotpotQA subset. Measure entity and relation recall before testing a provider-backed extraction strategy on fresh labels |
| Attribution of improvement | Graph mode bundles multiple changes. Add a matched traversal-only ablation and repeated trials on an idle host |
| Identity and verification | Matching scores remain uncalibrated. Exact spans can contain irrelevant or false statements. Evaluate independently labeled identity and entailment sets |
| Generalization | Controlled labels are synthetic and previously evaluated. HotpotQA selection is biased toward literal mentions. There was no new human review or full Ragas run |
| Cost and reproducibility | No measured energy or host cost. CPU inference uses unpriced local models. Floating transitive dependencies and image tags need deployment locks |
| Infrastructure | Windows installation and native services were tested. macOS, Linux, full Compose, production failover, high load and backup restore remain unverified |
| Privacy and operations | Shared quotas, parser sandboxing, secure ingress, key management and third-party security assessment remain deployment work. Benchmark imports retain only summaries. Raw fixtures stay on disk |
| UI | Desktop Chrome and a narrow viewport passed. Screen readers, keyboard-only operation and physical phones still need coverage |

See [test evidence](test-and-verification-report.md) and [release gates](release-gates.md). This branch is suitable for a controlled demonstration. No production certification is implied.
