# Test and verification report

## Environment

Windows, PowerShell, CPython 3.12.0, Node 22.19.0, Next.js 16.5.3, headless Chrome and Playwright. Native test services used PostgreSQL 16.16, Neo4j Community 5.26.5 and Qdrant 1.20.4 on loopback. Docker was unavailable. Cached MiniLM embeddings and cross-encoder ran with HF_HUB_OFFLINE=1 and two OMP and MKL threads. The main regression environment was reused. The judge ran in a separate environment with the serving requirements and Ragas 0.4.4.

## Executed checks

Invoke Python commands from the repository root with the test environment active. Native tests additionally require exported database settings, JWT_SECRET, WORKSPACES and empty dedicated workspaces. Keep fixtures separate from real user data. The server suite expects two empty workspaces, the browser suite one. The browser test starts local API and web processes on ports 8000 and 13792.

| Command | Evidence |
|---|---|
| `python -m pytest -q --tb=short` | 24 passed in 40.49 seconds with one warning about local Qdrant payload indexing. SQLite and local Qdrant coverage is separate from server testing |
| `ruff check --isolated --select E9,F graphmind tests benchmarks` | Passed syntax and selected static checks |
| `python -m tests.servers` | Passed native RLS, database pool reconnect, projection counts, missing build repair, four modes, cross-workspace exclusion, re-index, absent bridge and purge |
| `python -m tests.servers` with chat roles | Passed the separate provider branch with two turns and a new Python process opening all four messages |
| `npm.cmd run build` in web | Production compilation, TypeScript and static generation passed. Next ignored an unrelated parent lock file |
| `python -m tests.browser` | Passed live HTTP two-hop withdrawal, four-file browser upload, adaptive answer, relationship trace, source preview, 20 evaluator requests, dashboard import, 390 by 844 viewport overflow check and deletion |
| `npm.cmd audit --omit=dev` in web | Zero reported vulnerabilities |
| `uvx pip-audit --path .venv/Lib/site-packages --progress-spinner off --timeout 6` | No known findings for audited packages. Local torch 2.16.0+cpu wheel skipped |
| `python -m benchmarks.fixtures` | Disjoint development and held-out fixtures. SQL checks and distribution assertions passed |
| `python -m benchmarks.run dev benchmarks/results/dev` and `python -m benchmarks.run test benchmarks/results/test` | 90 and 750 rows with zero execution errors. [Raw results and limitations](EVALUATION_REPORT.md) |
| `python -m benchmarks.judge benchmarks/results/dev 1` followed by `python -m benchmarks.judge benchmarks/results/dev 1 context_recall` | Four metrics plus one validation failure. The named retry succeeded after schema constraints. A multiprocess resource tracker cleanup warning appeared at interpreter exit |

Use new result directories when reproducing. Saved files use exclusive creation. The browser suite also runs `python tests/live.py` and `python -m graphmind.evaluate examples/benchmark.jsonl`. Twenty evaluator responses without execution errors do not imply twenty correct answers.

## Model integration

The local llama.cpp server used Qwen2.5-0.5B-Instruct Q4_K_M, a local alias, schema responses and a loopback Chat Completions endpoint. Set CHAT_SCHEMA=1, CHAT_URL and both GENERATE_MODEL and VERIFY_MODEL. Use separate empty workspaces and unset these roles for the standard server branch. No external credentials were needed.

The first question identified the supplier of PART-7. The next resolved the pronoun to ORG-42, returned Bengaluru and cited two sources. The final provider run recorded 81 input and 9 output tokens for generation on the first turn and 87 and 6 for verification. The second turn recorded 100 and 9, then 106 and 6. Independent calls used the same weights. This is a connectivity and persistence check with one synthetic conversation.

## Regressions and limits

The suite exposed traversal state type mixing, document identity collisions, a single-hop provider bypass and a year misidentified as a graph entity. The provider and year fixes passed a 22-test rerun. A later strict missing-predicate check exposed an absent traversal counter on rejected plans. It now starts at zero. A separate high-fan-out case exercises actual expansion.

The browser and judge checks were performed before the last planner refinements. No Docker test, load campaign, full production restore, external judge comparison or independent human dataset review took place.
