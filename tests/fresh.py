"""Fresh local installation smoke test, using disposable paths and shared download caches."""

import os
import sys
import subprocess
import tempfile
import shutil
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        for name in ["configure.py", "manage.py", "requirements.txt", "local.ps1"]:
            shutil.copy(name, path)
        shutil.copytree(
            "graphmind",
            path / "graphmind",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copytree(
            "web",
            path / "web",
            ignore=shutil.ignore_patterns(
                "node_modules", ".next", ".env*", "*.tsbuildinfo"
            ),
        )

        def run(*args, cwd=path):
            subprocess.run(
                args,
                cwd=cwd,
                check=True,
                env={
                    k: v
                    for k, v in os.environ.items()
                    if k
                    not in {
                        "WORKSPACES",
                        "JWT_SECRET",
                        "DATABASE_URL",
                        "QDRANT_URL",
                        "NEO4J_URI",
                        "VIRTUAL_ENV",
                    }
                    and not k.endswith("_MODEL")
                }
                | {"UV_LINK_MODE": "copy"},
            )

        py = path / (
            ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
        )
        run("uv", "venv", "--python", "3.12")
        run(
            "uv",
            "pip",
            "install",
            "torch",
            *(
                []
                if sys.platform == "darwin"
                else ["--index-url", "https://download.pytorch.org/whl/cpu"]
            ),
        )
        run("uv", "pip", "install", "-r", "requirements.txt")
        run(py, "manage.py", "init")
        before = (path / ".env").read_bytes()
        run(py, "manage.py", "init")
        assert before == (path / ".env").read_bytes()
        run(py, "manage.py", "check")
        if os.name == "nt":
            run(
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                "local.ps1",
                "check",
            )
        run(
            shutil.which("npm.cmd" if os.name == "nt" else "npm"),
            "ci",
            cwd=path / "web",
        )
        print(
            "Fresh backend initialization, repeat initialization and frontend installation passed."
        )


if __name__ == "__main__":
    main()
