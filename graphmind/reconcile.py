"""Offline projection maintenance. Stop workers and writers before --repair."""

from collections import defaultdict
import sys, json
from sqlalchemy import select
from .db import db, active, Job, lock, env, workspaces
from .index import vectors, collection, scope, read_graph, project, cleanup
from .models import PROFILE


def reconcile(w, repair=False):
    report = {"active": 0, "missing": {}, "orphans": {}}
    with db(w) as s:
        lock(s, w)
        if s.scalar(
            select(Job.id).where(
                Job.w == w, Job.state.in_(["running", "queued", "retry_wait"])
            )
        ):
            raise RuntimeError("Finish pending jobs before reconciliation")
        rows = {c.id: c for c in s.scalars(active(w))}
        from .db import Document

        if s.scalar(
            select(Document.id).where(
                Document.w == w,
                Document.active.is_not(None),
                Document.profile != PROFILE,
            )
        ):
            raise ValueError("Re-index incompatible builds first")
        report["active"] = len(rows)
        expected = {(c.doc, c.build, c.id) for c in rows.values()}
        actual = defaultdict(set)
        if env("QDRANT_URL"):
            q = vectors()
            actual["qdrant"] = set()
            if q.collection_exists(collection):
                cursor = None
                while True:
                    points, cursor = q.scroll(
                        collection,
                        scroll_filter=scope(w=w),
                        limit=256,
                        offset=cursor,
                        with_payload=True,
                    )
                    for p in points:
                        actual["qdrant"].add(
                            (p.payload["doc"], p.payload["build"], str(p.id))
                        )
                    if cursor is None:
                        break
        if env("NEO4J_URI"):
            actual["neo4j"] = set()
            for item in read_graph(
                w,
                "MATCH (c:Chunk {w:$w}) RETURN c.doc AS doc,c.build AS build,c.id AS id",
            ):
                actual["neo4j"].add((item["doc"], item["build"], item["id"]))
        restore = set()
        for store, present in actual.items():
            report["missing"][store] = len(expected - present)
            report["orphans"][store] = len(present - expected)
            restore.update((doc, build) for doc, build, _ in expected ^ present)
        if repair:
            for doc, build in sorted(restore):
                cleanup(w, doc, build)
                batch = [c for c in rows.values() if c.build == build and c.doc == doc]
                for i in range(0, len(batch), 64):
                    project(w, batch[i : i + 64])
        report["rebuilt"] = len(restore) if repair else 0
    return report


if __name__ == "__main__":
    for workspace in workspaces():
        print(json.dumps(reconcile(workspace, "--repair" in sys.argv)))
