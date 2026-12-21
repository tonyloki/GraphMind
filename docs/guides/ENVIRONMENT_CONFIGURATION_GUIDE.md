# GraphMind configuration guide

The committed [.env.example](../../.env.example) is a field reference. **Do not copy the blank credentials.** Run `python configure.py` once in the project root. If .env exists, the exclusive create fails instead of replacing existing credentials. See [local launch steps](../../README.md).

## Settings actually consumed

| Name | Source and requirement | Effect |
|---|---|---|
| WORKSPACES | Generated, required | Comma-separated UUIDs. Initialize the database after changing this list. Without a workspace there is no usable tenant. |
| JWT_SECRET | Generated, required for API and issuer | At least 32 characters. A change invalidates all existing signatures. |
| POSTGRES_PASSWORD, APP_PASSWORD | Generated, required for Compose | Bootstrap PostgreSQL and create the non-superuser application role. Use URL-safe passwords. Existing volumes retain previous database credentials. |
| DATABASE_URL | Compose constructs it, optional locally | SQLAlchemy URL. Default sqlite:///graphmind.db relative to current working directory. Set postgresql+psycopg for a PostgreSQL service. |
| NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD | Compose sets URI, default user neo4j, password generated | URI enables Bolt integration. Password required with authenticated server. Without URI, SQL facts drive in-process traversal. |
| QDRANT_URL, QDRANT_KEY | Compose supplies URL. Key only for protected installations | No URL selects exact local cosine. :memory: is single-process test storage only. Keep API and worker on the same persistent collection. |
| EMBED_MODEL, RANK_MODEL | Optional | Sentence Transformers IDs or paths. Defaults are all-MiniLM-L6-v2 and ms-marco-MiniLM-L6-v2 under sentence-transformers and cross-encoder respectively. Use identical settings across processes. |
| HF_HOME, HF_HUB_OFFLINE, HF_TOKEN | Optional library settings | Cache location, offline flag after downloading both models, optional Hub token for private artifacts. Public defaults worked without a key. |
| CHAT_URL, CHAT_KEY | Optional shared Chat Completions POST endpoint and bearer key | Needed only for enabled chat roles without overrides. A local endpoint may accept keyless requests. No implicit vendor endpoint. |
| EXTRACT_MODEL, PLAN_MODEL, GENERATE_MODEL, VERIFY_MODEL | Optional per-role model IDs | Enable LLM extraction, adaptive planning, claim generation and verification respectively. Configure VERIFY_MODEL when enabling generation. Closed rules can finish an answer without a chat request. |
| ROLE_URL, ROLE_KEY | Optional per-role overrides | Replace ROLE with EXTRACT, PLAN, GENERATE or VERIFY. Overrides fall back to shared settings. Never send a shared key to an unapproved override endpoint. |
| CHAT_SCHEMA | Optional, defaults off | Set to 1 for providers supporting JSON schema response format. Also sets temperature zero and a 512-token output cap. |
| ROLE_INPUT_USD_PER_M, ROLE_OUTPUT_USD_PER_M | Optional per-role prices per million tokens | Set both for a role. Unknown cost stays null. Only successful online chat calls with usage are priced. This excludes model hosting, ingestion and judging. |
| API_INTERNAL | Next.js build or development process | Proxy destination. Defaults to http://127.0.0.1:8000. The web Dockerfile builds with http://api:8000. Rebuild after changing it. |
| API_URL, EVAL_WORKSPACE, EVAL_TOKEN | Evaluator and live tests | API root defaults to loopback port 8000. Supply reader token for evaluation and dedicated admin for live lifecycle tests. The local eval launcher issues its own token. |
| JUDGE_MODEL, OPENAI_API_KEY, OPENAI_BASE_URL | Optional evaluation only | JUDGE_MODEL enables Ragas with AsyncOpenAI. Configure an approved endpoint and client credentials separately. Do not enable for sensitive fixtures without data approval. |

## Advanced configuration

| Variable | Purpose |
|---|---|
| RESOLVE_MODEL, RESOLVE_URL, RESOLVE_KEY | Optional identity review advice. No automatic write access |
| REQUESTS_PER_MINUTE | Positive integer per process and workspace actor. Defaults to 300 |
| JUDGE_URL, JUDGE_MODEL, JUDGE_KEY | Standalone benchmarks.judge endpoint, alias and optional bearer secret. Separate from graphmind.evaluate and its OpenAI configuration |
| JUDGE_EMBED_MODEL | Local Sentence Transformers path or ID for Ragas comparison |
| RAGAS_DO_NOT_TRACK | Set true in the evaluation environment to disable Ragas tracking |

## Loading and operating boundaries

- The backend reads process environment at import and runtime. Direct Python commands do not read .env automatically. The PowerShell launcher reads simple unquoted uppercase assignments, now including digits such as the 4 in NEO4J. No variable substitution or shell evaluation. The web action returns before loading root .env. Set API_INTERNAL in its process before launch.
- Compose interpolates root .env and passes only named settings. It builds service addresses internally. Per-role URLs, keys, pricing, QDRANT_KEY, custom Neo4j user and evaluator credentials need explicit service overrides if used. No Redis configuration exists.
- Without external API keys, public embeddings, cross-encoding, indexing, rule extraction, bounded graph expansion, schema-aware reasoning, excerpts, citations, the browser and custom metrics work. First downloads need network access. Chat-based extensions require an actual compatible service. Authorization tokens are local credentials regardless of model choice.
- On any embedding or extraction profile change, re-index each active document. The graph schema changed to add directed assertion endpoints. This release uses profile v3. A workspace with incompatible active builds fails queries until the rebuild completes. Changing only the server destination also requires repopulating that store.

## Secret hygiene and fresh installation

.gitignore excludes .env variants except .env.example, caches, PEMs, local database files, data and logs. Ignore rules do not protect tracked files, force-added files, other credential formats, terminal transcripts or credentials pasted into documentation. Keep generated tokens out of command history, screenshots and client builds. Avoid publishing expanded Compose config. Rotate any accidentally committed secret.

The original setup covered local launch but lacked the added format and browser test packages. Install requirements-test.txt for the full tests and Chrome for tests.browser. A successful build against an existing cache does not certify a pristine host or a Compose deployment. Check [test evidence](../reports/TEST_AND_VERIFICATION_REPORT.md) before deployment.
