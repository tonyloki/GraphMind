# Regression and verification record

Windows 10 build 19045, Python 3.12.0, Node 22.19.0, Next.js 16.5.3 and Chrome. Intel Core i5-8350U, CPU torch 2.16.0+cpu, Transformers 5.27.1, Sentence Transformers 6.3.0 and LangGraph 1.3.5. Native services used PostgreSQL 16.16, Neo4j Community 5.26.5 and Qdrant 1.20.4. The launcher stopped the dedicated database processes after the suite.

## Backend and frontend

Commands below use an activated Python environment. Native commands require exported connection settings and dedicated empty workspace UUIDs. The two model caches were available locally. HF_HUB_OFFLINE=1, MKL_NUM_THREADS=2 and OMP_NUM_THREADS=2 were set for model runs.

```text
python -m pytest -q --tb=short
30 passed, 1 warning in 48.83s

ruff check --isolated --select E9,F graphmind tests benchmarks manage.py configure.py
All checks passed!

cd web
npm.cmd run build
Compiled successfully in 14.6s
Finished TypeScript in 14.0s
Generating static pages using 4 workers (3/3)
```

The warning concerns ineffective payload indexes in local Qdrant. Native Qdrant checks ran separately. Next ignored an unrelated parent lockfile. Tests cover planning, directed and missing relationships, claim integrity, persistence, isolation, rate limits, malformed files, document lifecycle, run validation and benchmark scoring.

## Clean install

```text
python -m tests.fresh
Storage ready
Storage ready
Storage ready
Storage ready
added 32 packages, and audited 33 packages in 3m
found 0 vulnerabilities
Fresh backend initialization, repeat initialization and frontend installation passed.
```

The test copies project source to a temporary directory, creates a new Python 3.12 virtual environment, installs CPU torch and serving requirements, initializes twice, compares the generated settings, checks readiness via Python and PowerShell and runs npm ci. Download caches were shared. A previous attempt hit a locked Windows package during cleanup. The successful retry used independent copies.

## Native checks

```text
python -m graphmind.health --init
Storage ready

python -m tests.browser
Live two-hop and withdrawal checks passed.
Browser upload, adaptive answer, relationships and source opened
Missing ownership bridge abstention verified
Evaluator, dashboard and deletion verified

python -m tests.servers
Repeat initialization with an active reader verified
PostgreSQL RLS, pool reconnect, vector count and Neo4j assertions verified
graph verified
adaptive verified
hybrid verified
vector verified
Reindex, missing bridge and purge verified
```

The browser run used CAPTURE_DEMO=1 and one new workspace. It started Uvicorn, the worker, the production Next.js build and Chrome. It ran the five example questions across four modes, uploaded the HotpotQA summary, checked 390 by 844 layout width and deleted the ownership source. The server suite used two other workspaces and verified projection repair. Earlier model integration results are in the [previous report](../docs/archive/reports/TEST_AND_VERIFICATION_REPORT.md).

Two additional failures were fixed. A test used a SQLite file after teardown. It now runs inside the owning test module. Running browser setup during native retrieval exposed a PostgreSQL schema lock deadlock. Repeated initialization now checks existing policy configuration and avoids unnecessary exclusive locks. The new regression holds an active read lock and requires initialization to complete with a two-second lock timeout.

## Benchmark execution

```text
python -m benchmarks.hotpot benchmarks/hotpot50
500 50
python -m benchmarks.native hotpot50 benchmarks/results/native-hotpot50
indexed 500
python -m benchmarks.native controlled benchmarks/results/native-controlled
indexed 140
python -m benchmarks.report
```

Selected output lines are shown above. Both runs used a fresh workspace. Report generation verifies dataset hashes and the complete set of case and mode pairs. The 150 HotpotQA rows and 360 controlled rows contain zero execution errors. See [comparison](benchmark-comparison.md) and [reproduction steps](../docs/evaluation.md). Use new output directories to avoid overwriting evidence.

The sole cached snapshots were 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 for all-MiniLM-L6-v2 and 233902d25c440f23af6f7d6e94d2946bac0bee0a for ms-marco-MiniLM-L6-v2. Results can vary with server index state, ordering ties and hardware. Docker was unavailable. No Unix installation or full Compose result is claimed.
