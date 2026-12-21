# GraphMind

GraphMind answers questions across private document collections and links each claim to its source passages. It combines vector search, BM25, knowledge graph traversal, and cross-encoder reranking in a bounded LangGraph workflow.

[Documentation](docs/README.md) · [Configuration](docs/guides/ENVIRONMENT_CONFIGURATION_GUIDE.md) · [Test results](docs/reports/TEST_AND_VERIFICATION_REPORT.md) · [Roadmap](docs/reports/REMAINING_WORK.md)

## Follow a question across three documents

> Where is the owner of the supplier of PART-7 based?

```mermaid
flowchart LR
    P["PART-7"] -->|supplied by| S["ORG-42"]
    S -->|owned by| H["HOLD-9"]
    H -->|based in| C["Bengaluru"]
```

The answer is **Bengaluru**. [Parts](examples/parts.txt) identifies the supplier, [ownership](examples/ownership.txt) connects it to the parent company, and [headquarters](examples/headquarters.txt) gives the parent's location. The [office record](examples/offices.txt) lists Chennai for the supplier itself. That distinction is why the middle link matters.

## Quick start on Windows

Install Python 3.12, uv, Node.js 22, and npm. Run these commands in PowerShell from the repository root.

```powershell
uv venv --python 3.12
uv pip install torch --index-url https://download.pytorch.org/whl/cpu
uv pip install -r requirements.txt
Push-Location web
npm.cmd ci
Pop-Location
.\local.ps1 init
```

Run each command in a separate terminal.

| Process | Command |
|---|---|
| FastAPI | `.\local.ps1 api` |
| Ingestion worker | `.\local.ps1 worker` |
| Next.js | `.\local.ps1 web` |

Run `.\local.ps1 token` in another terminal. Open [GraphMind](http://127.0.0.1:3000) and enter the workspace ID and token. Keep the generated `.env` and token private.

Upload the four text files in [examples](examples/), select **Graph**, and ask the question above. Open the citations to inspect each step. Delete `ownership.txt` and ask again. GraphMind should abstain because it can no longer establish who owns the supplier.

The local demo downloads public models on first use and needs no hosted model key. It uses SQLite, exact vector search, and in-process graph traversal. See the [running guide](docs/guides/running-graphmind.md) for PostgreSQL, Neo4j, Qdrant, optional language models, and evaluation.

## Advanced workspace

Open a conversation and ask **Who supplies PART-7?** followed by **Where is the owner of it based?**. Inspect the resolved question, verification results and citations. Administrators can review identity candidates and import [summary.json](benchmarks/results/test/summary.json) under Compare saved benchmarks.

The [evaluation report](docs/reports/EVALUATION_REPORT.md) covers 150 controlled questions, five retrieval configurations and a one-row Ragas smoke test. The [architecture and API](docs/ARCHITECTURE.md), [deployment guide](docs/guides/DEPLOYMENT_GUIDE.md) and [security review](SECURITY.md) describe the operating limits. Re-index older workspaces after upgrading to extraction profile v3.

## Repository layout

| Directory | Contents |
|---|---|
| [graphmind/](graphmind/) | Python API, worker, storage adapters, retrieval, reasoning, and evaluation |
| [web/](web/) | Next.js and TypeScript workspace |
| [benchmarks/](benchmarks/) | Synthetic splits, independent label checks, scoring tools and raw results |
| [examples/](examples/) | Sample documents and labeled questions |
| [tests/](tests/) | Regression, server, browser, and provider checks |
| [docs/](docs/) | Setup guides, architecture proposals, audit reports, and benchmark records |

**Deployment status** — The native database integrations have been exercised with a small synthetic corpus. Full Docker Compose deployment, large-scale recovery, and production-scale quality remain [open work](docs/reports/REMAINING_WORK.md). Use controlled test data while evaluating the system.
