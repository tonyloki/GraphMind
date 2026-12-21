"""Read-only dependency probes shared by the API and local launchers."""

import os
import sys
import time


def check(initialized=True):
    from sqlalchemy import text
    from .db import engine, workspaces, Workspace, db
    from .index import graph, vectors

    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    if not workspaces() or len(os.getenv("JWT_SECRET", "")) < 32:
        raise RuntimeError("settings")
    if initialized:
        for w in workspaces():
            with db(w) as s:
                if s.get(Workspace, (w, w)) is None:
                    raise RuntimeError("workspace")
    if os.getenv("QDRANT_URL"):
        vectors().get_collections()
    if os.getenv("NEO4J_URI"):
        graph().verify_connectivity()


def wait(initialized=True, attempts=20):
    for i in range(attempts):
        try:
            check(initialized)
            return
        except Exception as exc:
            if i + 1 == attempts:
                raise SystemExit(
                    f"Readiness failed ({type(exc).__name__}). Check database URLs, credentials and workspace initialization."
                ) from None
            time.sleep(2)


if __name__ == "__main__":
    if "--init" in sys.argv:
        wait(False)
        from .db import init

        init()
    wait()
    print("Storage ready")
