# GraphMind

Search private document collections with dense retrieval, BM25, graph expansion and a bounded LangGraph workflow. Every displayed source has a document, revision, build, chunk, canonical character range and SHA-256 digest.

[Implementation audit](IMPLEMENTATION_AUDIT_REPORT.md) | [Feature evidence](FEATURE_COMPLETION_MATRIX.md) | [Verification](TEST_AND_VERIFICATION_REPORT.md) | [Configuration](ENVIRONMENT_CONFIGURATION_GUIDE.md) | [Open work](REMAINING_WORK.md)

**Current scope** · Working local application and Compose configuration. The seven architecture documents describe the target design. Read [deployment limits](#deployment-limits) before using sensitive data.

## Windows quick start

Use Python 3.12, uv, Node 22 and npm. From the repository root in PowerShell, run the installation commands once.

```powershell
uv venv --python 3.12
uv pip install torch --index-url https://download.pytorch.org/whl/cpu
uv pip install -r requirements.txt
Push-Location web
npm.cmd ci
Pop-Location
.\local.ps1 init
```

Start each process in its own terminal in this folder.

```powershell
.\local.ps1 api
.\local.ps1 worker
.\local.ps1 web
```

Run `.\local.ps1 token` in another terminal. Paste the workspace UUID and one-hour token into [the web app](http://127.0.0.1:3000). Keep tokens and the generated .env private. The client stores credentials in component memory. The [API explorer](http://127.0.0.1:8000/docs) exposes the implemented request schema.

Use [the configuration guide](ENVIRONMENT_CONFIGURATION_GUIDE.md) for optional provider settings. Existing v1 workspaces must re-index after the graph profile change.

The local profile uses SQLite, exact cosine ranking over real embeddings and in-process traversal of persisted relationships. Use one worker with this profile. The first ingestion and first reranked query require network access to download [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [ms-marco-MiniLM-L6-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2). Set HF_HUB_OFFLINE=1 after caching both if desired.

### Try a two-document question

1. Upload the four text files from `examples/`. Wait for both jobs to complete.
2. Select graph and ask “Where is the company that supplies PART-7 based?”
3. Open the citations to inspect the supplier and location records. The join rule requires both records and rejects ambiguous matches in the retrieved evidence.
4. Delete the parts document and ask again. The answer should abstain. Re-indexing preserves the source revision and creates new chunk IDs.

## Compose

Use Docker with Compose v2. Generate settings once with `python configure.py` if .env does not exist. Run the commands below in PowerShell. The Compose database is separate from the local profile. Issue a token for that database.

```powershell
docker compose up -d --build
docker compose logs init worker
$workspace = ((Get-Content .env | Select-String '^WORKSPACES=').Line -split '=')[1].Split(',')[0]
docker compose exec api python -m graphmind.token $workspace local admin
```

Open the same web address. The API and web ports bind to loopback. PostgreSQL, Neo4j and Qdrant stay inside the Compose network. Model files and databases use named volumes. Stop with `docker compose down`. The PostgreSQL initialization script creates a non-superuser role on a fresh volume. Changing credentials in .env alone does not rotate existing database passwords.

Configure WORKSPACES as a comma-separated UUID list before initialization. Run the database initializer again after adding workspaces. Use `python -m graphmind.token WORKSPACE_UUID ACTOR ROLE` inside the configured API environment to grant reader, editor or admin, or pass revoke to withdraw access. Reissuing a grant invalidates the previous token for that actor and workspace. Readers query sources, editors manage ingestion, and admins can delete.

## Models and evidence

- EMBED_MODEL and RANK_MODEL accept Sentence Transformers compatible model paths or repository IDs. Use consistent settings in API and worker. Re-index all documents after embedding or extraction changes. Queries fail closed on incompatible profiles.
- Local extraction recognizes the explicit relations in [models.py](graphmind/models.py). Identifiers such as ORG-42 anchor cross-document expansion. The default answer path renders exact supporting excerpts as partial answers. [Closed joins](graphmind/joins.py) compose explicit supplier, owner, manufacturer and location statements. Other compositional conclusions require a generator.
- To use a [Chat Completions compatible endpoint](https://developers.openai.com/api/reference/resources/chat), set CHAT_URL to the full POST URL and CHAT_KEY if needed. Set EXTRACT_MODEL, PLAN_MODEL, GENERATE_MODEL and VERIFY_MODEL to approved model IDs. Generation requires verification. Roles can use separate ROLE_URL and ROLE_KEY settings in the process environment, for example VERIFY_URL. Add those overrides to Compose explicitly when needed. The adapter expects JSON text in choices[0].message.content.
- Hosted models receive questions or document text. Use only endpoints approved for **every workspace** in the deployment. Disable external tracing. No model can execute queries, call tools or change application permissions. Model judgments may be wrong. Review the underlying spans.

## Verification and evaluation

```powershell
uv pip install -r requirements-test.txt
.venv\Scripts\python.exe -m pytest -q
Push-Location web
npm.cmd run build
Pop-Location
```

The tests use disposable SQLite storage and the real Qdrant local engine, embedding model and cross-encoder. The local engine does not exercise server payload indexes. For a running stack set EVAL_WORKSPACE and EVAL_TOKEN to a dedicated empty test workspace and admin token, then run `python tests/live.py`. This creates two documents, checks a graph answer and deletion, then removes its test documents.

After uploading all four example files, run `.\local.ps1 eval` or set EVAL_WORKSPACE and EVAL_TOKEN and run `python -m graphmind.evaluate examples/benchmark.jsonl`. API_URL defaults to http://127.0.0.1:8000. Each JSONL line records one case and mode with elapsed time, literal reference match, required quote coverage, citation integrity and abstention. These checks do not establish semantic accuracy. For optional Ragas faithfulness, install ragas==0.4.4 and openai in a separate evaluator environment, then configure JUDGE_MODEL and the OpenAI client environment for approved fixtures only. Judge calls send answers and excerpts to the provider.

## Deployment limits

- Use controlled test data until full Compose, restore, load and isolation tests pass. The development issuer uses a shared signing secret. Production still needs managed identity, TLS, secret rotation, admission limits, audit retention and a separate migration role.
- Original bytes are stored in SQL. Uploads support UTF-8 text, CSV, DOCX body paragraphs and tables, and text-bearing PDF up to 20 MB. Parsing runs in a subprocess with timeout and Linux resource limits. There is no OCR, malware scanner or network sandbox. Canonical offsets use page text joined by one newline. The splitter uses character windows and some long token sequences can truncate at the model limit.
- A workspace is one visibility group. Publication is guarded by generation and epoch. Jobs retry transient failures. SQL filters reject stale projection IDs. Full reconciliation, erasure proofs across backups and durable outbox recovery remain open. There is no live profile migration or historical revision browser.
- Extraction and joins are intentionally conservative. Graph expansion is bounded to three rounds. The service does not implement fuzzy identity review, unrestricted logical inference or corpus-wide summarization. Provider calls, distributed dependencies, retrieval quality, throughput and production thresholds require environment-specific validation.
- The running API uses file names for display names, UUID pagination cursors and numeric job timestamps. The proposed signed cursors, full audit ledger and rich diagnostics are future work.

[Architecture](SYSTEM_ARCHITECTURE.md) · [Algorithms](TECHNICAL_SPECIFICATION.md) · [Schema](DATABASE_SCHEMA.md) · [HTTP proposal](API_SPECIFICATION.md) · [Decisions](TECHNOLOGY_DECISIONS.md) · [Evaluation](EVALUATION_STRATEGY.md) · [Roadmap](IMPLEMENTATION_ROADMAP.md)
