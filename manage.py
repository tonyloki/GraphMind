"""Cross-platform GraphMind process launcher. Run from an activated Python environment."""

import argparse, os, shutil, socket, subprocess, sys, uuid
from pathlib import Path
from configure import configure

ROOT = Path(__file__).resolve().parent


def require(name):
    binary = shutil.which(name)
    if not binary:
        raise SystemExit(f"Install {name} and add it to PATH.")
    return binary


def port(number):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", number))
        except OSError:
            raise SystemExit(
                f"Port {number} unavailable. Stop the existing listener and retry."
            ) from None


def settings(compose=False):
    configure()
    for line in Path(".env").read_text(encoding="utf8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not key.isidentifier():
            raise SystemExit("Use simple NAME=value entries in .env.")
        os.environ.setdefault(key, value)
    try:
        ids = [str(uuid.UUID(x.strip())) for x in os.environ["WORKSPACES"].split(",")]
        if (
            len(os.environ["JWT_SECRET"]) < 32
            or int(os.getenv("REQUESTS_PER_MINUTE", "300")) < 1
        ):
            raise ValueError
    except (KeyError, ValueError):
        raise SystemExit(
            "Check WORKSPACES UUIDs, JWT_SECRET (32+ characters) and REQUESTS_PER_MINUTE in .env."
        ) from None
    if compose and any(
        not os.getenv(k)
        for k in ("POSTGRES_PASSWORD", "APP_PASSWORD", "NEO4J_PASSWORD")
    ):
        raise SystemExit(
            "Compose requires all three database passwords. See docs/setup.md."
        )
    if os.getenv("GENERATE_MODEL") and not os.getenv("VERIFY_MODEL"):
        raise SystemExit("Set VERIFY_MODEL with GENERATE_MODEL.")
    for role in ("GENERATE", "VERIFY", "PLAN", "EXTRACT", "RESOLVE"):
        if os.getenv(role + "_MODEL") and not (
            os.getenv(role + "_URL") or os.getenv("CHAT_URL")
        ):
            raise SystemExit(f"Set CHAT_URL or {role}_URL.")
    return ids[0]


def run(*cmd, cwd=ROOT):
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode:
        raise SystemExit(result.returncode)


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=["init", "api", "worker", "token", "web", "eval", "check", "compose"],
    )
    action = parser.parse_args().action
    if action == "web":
        node = require("node")
        if (
            int(
                subprocess.check_output(
                    [node, "-p", "process.versions.node.split('.')[0]"]
                )
            )
            < 22
        ):
            raise SystemExit("Install Node.js 22 or later.")
        if not Path("web/node_modules/next").exists():
            raise SystemExit("Run npm ci in web first.")
        port(3000)
        return run(
            require("npm.cmd" if os.name == "nt" else "npm"),
            "run",
            "dev",
            "--",
            "--hostname",
            "127.0.0.1",
            cwd=ROOT / "web",
        )
    if action == "compose":
        docker = require("docker")
        run(docker, "compose", "version")
        run(docker, "info", "--format", "{{.ServerVersion}}")
        settings(True)
        run(docker, "compose", "config", "--quiet")
        for service, n in [("api", 8000), ("web", 3000)]:
            if not subprocess.check_output(
                [docker, "compose", "ps", "-q", service]
            ).strip():
                port(n)
        return run(
            docker, "compose", "up", "--build", "-d", "--wait", "--wait-timeout", "300"
        )
    if sys.version_info < (3, 12):
        raise SystemExit("Activate Python 3.12 or later.")
    import importlib.util

    for name in [
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "neo4j",
        "qdrant_client",
        "langgraph",
        "sentence_transformers",
        "jwt",
        "psycopg",
    ]:
        if importlib.util.find_spec(name) is None:
            raise SystemExit(
                f"Missing {name}. Install requirements.txt in the active environment."
            )
    w = settings()
    if action == "api":
        port(8000)
    py = sys.executable
    if action == "init":
        return run(py, "-m", "graphmind.health", "--init")
    from graphmind.health import wait

    wait(attempts=1 if action == "check" else 3)
    if action == "check":
        print("Storage ready")
    elif action == "api":
        run(
            py,
            "-m",
            "uvicorn",
            "graphmind.api:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        )
    elif action == "worker":
        run(py, "-m", "graphmind.worker")
    elif action == "token":
        print(w, flush=True)
        run(py, "-m", "graphmind.token", w, "local", "admin")
    elif action == "eval":
        os.environ.update(
            EVAL_WORKSPACE=w,
            EVAL_TOKEN=subprocess.check_output(
                [py, "-m", "graphmind.token", w, "evaluator", "reader"], text=True
            ).strip(),
        )
        run(py, "-m", "graphmind.evaluate", "examples/benchmark.jsonl")


if __name__ == "__main__":
    main()
