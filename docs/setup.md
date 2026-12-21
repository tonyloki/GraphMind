# First run

Use Python 3.12, uv, Node.js 22 and npm. The local stack uses one SQLite database, exact vector search and graph traversal over SQL facts. The first ingestion and reranked query download public Sentence Transformers weights. No hosted account is required. See [configuration](configuration.md) for optional providers and native databases.

## Windows PowerShell

From the project root, install the CPU build and initialize a workspace.

```powershell
uv venv --python 3.12
uv pip install torch --index-url https://download.pytorch.org/whl/cpu
uv pip install -r requirements.txt
npm.cmd --prefix web ci
.\local.ps1 init
.\local.ps1 check
```

Start each process in its own PowerShell window in this directory.

| Process | Command |
|---|---|
| API | `.\local.ps1 api` |
| Worker | `.\local.ps1 worker` |
| Frontend | `.\local.ps1 web` |
| Workspace ID and admin token | `.\local.ps1 token` |

If your PowerShell policy blocks scripts, use `.venv\Scripts\python.exe manage.py init` and substitute the action as needed.

## macOS and Linux

```sh
uv venv --python 3.12
case "$(uname -s)" in
  Darwin) uv pip install torch ;;
  Linux) uv pip install torch --index-url https://download.pytorch.org/whl/cpu ;;
esac
uv pip install -r requirements.txt
npm --prefix web ci
.venv/bin/python manage.py init
.venv/bin/python manage.py check
```

Run each command below in its own terminal at the project root.

```sh
.venv/bin/python manage.py api
.venv/bin/python manage.py worker
.venv/bin/python manage.py web
.venv/bin/python manage.py token
```

These Unix instructions share the Python launcher with Windows. They have not been executed on macOS or Linux in this audit.

## Docker Compose

Install Python and Docker with a recent Compose v2 supporting wait and wait-timeout. From a clean checkout with Docker running, the single startup command is

```sh
python manage.py compose
```

On Unix use python3 if needed. The command generates missing settings, checks the daemon, Compose configuration and published ports, builds services and waits for health checks. Initialization polls PostgreSQL, Bolt and Qdrant before creating SQL tables. Compose uses its own database and credentials. Run `docker compose exec api python -m graphmind.token WORKSPACE_UUID local admin` with a UUID from WORKSPACES. Inspect `docker compose ps` and `docker compose logs --tail 60 init api worker` if startup fails. Stop with `docker compose down` to preserve named volumes. Docker was unavailable on the test host, so this full deployment remains unverified.

## Connect and verify

- Open [the workspace](http://127.0.0.1:3000). Connect with the issued UUID and token. Reissuing for the same actor replaces their grant.
- Check [liveness](http://127.0.0.1:8000/health/live), [storage readiness](http://127.0.0.1:8000/health/ready) and [API documentation](http://127.0.0.1:8000/docs). Readiness checks workspace rows and configured stores. It does not guarantee model availability or worker progress.
- Follow the [demo](demo.md). Watch jobs progress. If uploads stay queued, verify the worker shares the API's environment and database.
- Initialization preserves an existing .env. Never copy empty secrets from .env.example. Back up credentials before changing existing volumes. Use simple unquoted assignments. Exported environment variables take precedence over the file.
- Use [troubleshooting](troubleshooting.md) for port, provider and indexing failures. The launcher reports a busy 8000 or 3000 port. Stop the conflicting service before retrying.
