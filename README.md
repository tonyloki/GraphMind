# GraphMind

**Trace a multi-hop answer back to the documents that support it.**

[Setup](docs/setup.md) · [Architecture](ARCHITECTURE.md) · [Live demo script](docs/demo.md) · [Benchmark results](reports/benchmark-comparison.md) · [Verification report](reports/test-and-verification-report.md)

A search for a part's supplier can find the supplier's office and still miss the owner's headquarters. GraphMind combines passage retrieval with a graph of source-backed relationships. It shows the evidence for each step and can abstain when a required document disappears.

## Follow the evidence

> Where is the owner of the supplier of PART-7 based?

Three files establish the path from PART-7 to ORG-42, HOLD-9 and Bengaluru. A fourth mentions Chennai, the supplier's location. Delete [ownership.txt](examples/ownership.txt) and repeat the question to see [the missing-link result](docs/images/abstention.png).

![Real GraphMind answer with three directed links, verification results and source citations](docs/images/answer.png)

[Document library](docs/images/workspace.png) · [Retrieval inspection](docs/images/retrieval.png) · [Source preview](docs/images/citation.png) · [Evaluation dashboard](docs/images/dashboard.png)

## How it works

```mermaid
flowchart LR
    D[PDF, DOCX, TXT, CSV] --> W[Worker]
    W --> S[(PostgreSQL and BM25)]
    W --> V[(Qdrant)]
    W --> G[(Neo4j)]
    UI[Next.js] --> A[FastAPI]
    A --> R[LangGraph retrieval]
    S --> R
    V --> R
    G --> R
    R --> C[Rank and verify claims]
    C --> UI
```

- **Indexing** preserves document revisions, chunk locations and quoted spans. Rules extract explicit facts. Optional provider calls can propose more. Ambiguous names go to review. [Graph construction](docs/graph-construction.md)
- **Retrieval** combines Sentence Transformers, BM25, bounded graph expansion and cross-encoder reranking. The same answer policy checks source evidence in each mode. [Retrieval details](docs/retrieval.md)
- **Workspace** conversations persist by owner. Deleting evidence invalidates dependent histories. Administrators can review identities and import benchmark summaries. [Security](docs/security.md)

## Run locally

Use Python 3.12, uv, Node.js 22 and npm. [The setup guide](docs/setup.md) covers Windows PowerShell, macOS, Linux and Docker Compose. The local profile uses SQLite and in-process indexes. Public model weights download on first use.

```powershell
uv venv --python 3.12
uv pip install torch --index-url https://download.pytorch.org/whl/cpu
uv pip install -r requirements.txt
npm.cmd --prefix web ci
.\local.ps1 init
```

Start `.\local.ps1 api`, `.\local.ps1 worker` and `.\local.ps1 web` in separate terminals. Run `.\local.ps1 token`, connect at [localhost:3000](http://127.0.0.1:3000) and upload the four [example documents](examples/).

For a Docker host, the startup command is `python manage.py compose`. The full Compose stack remains unverified. Native PostgreSQL, Neo4j and Qdrant were exercised separately.

## What the benchmark shows

The three modes share the same corpus per suite and run without a chat model. The [50-question HotpotQA subset](benchmarks/hotpot50/NOTICE.md) tests natural-language evidence. The controlled suite contains 100 multi-hop questions with explicit identifiers and 20 negative cases.

<!-- results -->
| Metric | Dense | Hybrid | GraphMind |
|---|---:|---:|---:|
| HotpotQA context recall @ 10 | 87.0% | 95.0% | 95.0% |
| HotpotQA answer accuracy | 0.0% | 0.0% | 0.0% |
| Controlled multi-hop accuracy | 1.0% | 0.0% | 100.0% |
| Controlled correct abstention | 100.0% | 100.0% | 100.0% |
<!-- /results -->

![Answer accuracy and context recall at ten in two separate native benchmarks](reports/comparison.svg)

On HotpotQA the best context recall reached 95%, yet no mode produced a correct final answer. The default extractor missed the bridges needed to turn those passages into proofs. Structural faithfulness checks quotes and paths, so a faithful excerpt can still leave the question unanswered.

[Methodology](docs/evaluation.md) · [Interpretation](reports/evaluation-report.md) · [Raw results](benchmarks/results/) · [Uncertainty and latency](reports/benchmark-comparison.md)

## Limits and next steps

Current development priorities are broader relation extraction, calibrated identity review and independently judged answer quality on a new split. The implementation needs deployment, access-control and recovery testing at scale before handling sensitive production data. See the [Engineering assessment](reports/engineering-assessment.md), [release gates](reports/release-gates.md) and [contributing guide](CONTRIBUTING.md).
