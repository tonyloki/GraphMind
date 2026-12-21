# Test and verification report

Executed on Windows on 20 December 2026 with Python 3.12.0, Node 22.19.0, Next.js 16.5.3, Java 21 and real CPU embeddings and reranking. The native database processes used private disposable test data. All temporary servers were stopped after testing.

## Observed executions

| Code | Execution | Observed result | Limits |
|---|---|---|---|
| U | `python -m pytest -q` | Baseline 6 passed. Expanded final suite 12 passed in 79.68 s. Ruff E9 and F checks passed. | SQLite with local cosine or Qdrant memory mode. The expected Qdrant warning states local payload indexes do not exercise server indexing. |
| N | `python -m tests.servers` | Passed against PostgreSQL 16.16, Neo4j Community 5.26.5 and Qdrant 1.20.4 listening on separate loopback ports. Verified the role lacked superuser and RLS bypass, unfiltered SQL returned only three of four chunks, Qdrant scoped count and Neo4j support links matched, all four modes answered, graph and adaptive returned a length-three path, and re-index, withdrawal and final purge passed. | FastAPI TestClient and worker function calls. Dedicated two-workspace test. Ran before final direct-question ranking change. |
| R | Database recovery | Disposed and reopened SQL connections. Restarted the three native services. The first workspace retained 19 job records. Neo4j and Qdrant responded after restart. The second browser run succeeded. | The first run had already purged its active files. This does not prove active projection recovery, backup restore or failover. |
| B | `npm run build`, then `python -m tests.browser` | Production build and type check passed. Headless Chrome through Next.js and Uvicorn passed twice, including the final ranking and trace changes. Uploaded four files, asked the adaptive question, inspected relationships, opened a source, loaded the evaluator dashboard and deleted the files. The nested tests/live.py uploaded a separate pair and verified two-hop success and abstention after withdrawal. | Browser used real native databases. API and worker ran in threads sharing a process. Next.js ignored a lockfile outside the Git repository. Separate container networking remains unverified. |
| P | `python -m tests.provider` | Passed a real local generation and verification call with [Qwen2.5-0.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) served by [llama.cpp](https://github.com/ggml-org/llama.cpp) b13548. The answer contained the expected color and returned the exact citation. The call trace contained GENERATE and VERIFY. | One synthetic positive case, vector mode, CHAT_SCHEMA=1, identical weights for both calls. No external keys. No independent judge, false acceptance estimate, paid endpoint, LLM planning or LLM extraction test. |
| F | Isolated installation | Fresh uv Python 3.12 environment, CPU torch, requirements.txt, npm ci, PowerShell init and token commands, and imports of both Python entry modules succeeded. | Same machine and package caches. A separate production browser build used the main checkout. No untouched-host certification. |
| D | Compose | Docker CLI and Docker Desktop binary absent. Compose YAML parsed with all seven service entries. | **Blocked by environment**. Docker build, setup.sh inside PostgreSQL, named volumes, startup ordering and service DNS were not exercised. |
| E | `python -m graphmind.evaluate examples/benchmark.jsonl` | Two runs of 20 HTTP answers each with live databases. See observations below. | No Ragas judge, price validation or measured throughput. |

### Regression coverage

The expanded suite creates real TXT, PDF, DOCX and CSV inputs, includes Unicode and offset checks, and exercises idempotent upload, replacement, stale ETags, unsupported evidence, two- and three-hop claims, expired lease reclamation, role checks, revocation and isolation. A malformed text payload triggers worker failure. The DOCX invalid-archive case exercises job submission and execution but does not assert the final code. The provider and SQL outage tests use refused loopback connections and check HTTP 503. They do not exercise a mid-write outage of Neo4j or Qdrant. No broad injection resistance claim follows from the single rule-level negative fixture.

## Synthetic evaluation results

The four one-sentence files in examples/ supply one direct question, one two-hop question, one three-hop question and two deliberately unanswerable questions. Each mode answered the same cases. Retrieval could pack eight chunks. This is a small regression test with known answers and hand-authored relations. It cannot distinguish retrieval quality on a large corpus.

| Mode | Mean answer request time across 5 cases | Required quote recall@8 across 3 positives | Complete supported chains | Correct abstentions | Valid returned spans |
|---|---:|---:|---:|---:|---:|
| vector | 69.0 ms | 1.00 | 2/2 | 2/2 | 6/6 |
| hybrid | 84.4 ms | 1.00 | 2/2 | 2/2 | 6/6 |
| graph | 109.4 ms | 1.00 | 2/2 | 2/2 | 6/6 |
| adaptive | 131.2 ms | 1.00 | 2/2 | 2/2 | 6/6 |

Before the direct lookup fix, only one of three quotes matched the direct question's label in every mode. Graph and adaptive ranked the correct source third. After the fix, all modes ranked it first and cited it alone. The post-fix run had 24/24 valid citation round trips compared with 32/32 before. Exact hash validity alone missed the irrelevant evidence. Undefined denominators were excluded. The latency column excludes subsequent excerpt validation, with warmed models, a fixed mode order and no concurrent load. All benchmark answers used local rules or abstention. Unknown chat cost stays null.

[Before fix](benchmarks/before-direct-fix.jsonl) · [After fix](benchmarks/benchmark.jsonl) · [Fixture](../../../examples/benchmark.jsonl)

## Reproduction

1. Follow [configuration](../guides/environment-configuration-guide.md). Install requirements-test.txt. Run pytest from the repository root. Run npm ci and npm run build from web/.
2. For N provide two **empty disposable** workspaces, a non-superuser PostgreSQL URL, Neo4j URI and credentials, Qdrant server URL and signing secret. Export settings to the process. Run `python -m tests.servers`. Do not use production databases. The test initializes policies and issues grants.
3. For B keep those native services available, install Chrome and ensure ports 8000 and 13792 are free. Use the web build targeting loopback. Create .cache if missing. Run `python -m tests.browser`. It writes .cache/results.jsonl. Use only an empty disposable workspace and disable external providers.
4. For P use a compatible endpoint with CHAT_URL, GENERATE_MODEL and VERIFY_MODEL set. Enable CHAT_SCHEMA only when supported. Run `python -m tests.provider`. For E upload the four example texts before running the evaluator separately. Use explicitly approved data for external judges.
