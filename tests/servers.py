"""Destructive only to records created here. Use two dedicated empty test workspaces."""

import os, sys, subprocess, uuid
from fastapi.testclient import TestClient
from sqlalchemy import text
from graphmind.db import db, init, workspaces, engine, pg
from graphmind.api import app
from graphmind.worker import run
from graphmind.index import graph, vectors, scope, collection


def main():
    assert (
        pg and os.environ["QDRANT_URL"].startswith("http") and os.environ["NEO4J_URI"]
    )
    init()
    w, b = workspaces()[:2]
    client = TestClient(app)

    def issue(tenant):
        token = subprocess.check_output(
            [sys.executable, "-m", "graphmind.token", tenant, "smoke", "admin"],
            text=True,
        ).strip()
        return {"Authorization": "Bearer " + token}

    auth = {t: issue(t) for t in [w, b]}

    def base(t):
        return "/v1/workspaces/" + t

    def mutate(t, method, route, files=None, version=1):
        r = client.request(
            method,
            base(t) + route,
            headers={
                **auth[t],
                "If-Match": f'"{version}"',
                "Idempotency-Key": str(uuid.uuid4()),
            },
            files=files,
        )
        assert r.status_code == 202, r.text
        assert run(t)
        job = client.get(r.headers["Location"], headers=auth[t]).json()
        assert job["state"] == "succeeded", job
        return "/documents/" + job["document_id"]

    def ask(t, mode):
        r = client.post(
            base(t) + "/answers",
            headers=auth[t],
            json={
                "mode": mode,
                "question": "Where is the owner of the supplier of PART-7 based?",
            },
        )
        assert r.status_code == 200, r.text
        return r.json()

    for t in (w, b):
        assert client.get(base(t) + "/documents", headers=auth[t]).json()["items"] == []
    paths = {}
    try:
        for t, docs in [
            (
                w,
                [
                    "ORG-42 supplies PART-7.",
                    "HOLD-9 owns ORG-42.",
                    "HOLD-9 is based in Bengaluru.",
                ],
            ),
            (b, ["HOLD-9 is based in Zurich."]),
        ]:
            for body in docs:
                paths[t, body] = mutate(
                    t, "POST", "/documents", {"file": ("evidence.txt", body)}
                )
        with db(w) as s:
            assert not s.scalar(
                text(
                    "select rolbypassrls or rolsuper from pg_roles where rolname=current_user"
                )
            )
            assert s.scalar(text("select count(*) from chunks")) == 3
        engine.dispose()
        assert (
            vectors().count(collection, count_filter=scope(w=w), exact=True).count == 3
        )
        records, _, _ = graph().execute_query(
            "MATCH (a:Assertion {w:$w})-[:SUPPORTED_BY]->(c:Chunk {w:$w}) RETURN count(a) as n",
            w=w,
        )
        assert records[0]["n"] == 3
        print(
            "PostgreSQL RLS, pool reconnect, vector count and Neo4j assertions verified",
            flush=True,
        )
        for mode in ["graph", "adaptive", "hybrid", "vector"]:
            r = ask(w, mode)
            assert (
                r["status"] == "answered"
                and "Bengaluru" in r["answer"]
                and "Zurich" not in r["answer"]
            )
            assert len(r["claims"][-1]["premise_ids"]) == 3
            if mode in ("graph", "adaptive"):
                assert max(map(len, r["paths"])) == 3
            if mode == "adaptive":
                assert r["rewrites"]
            if mode == "hybrid":
                assert any(
                    "bm25" in c["channels"] and c["score"] is not None
                    for c in r["retrieval"]
                )
            print(mode, "verified", flush=True)
        assert ask(b, "graph")["status"] == "abstained"
        key = (w, "HOLD-9 owns ORG-42.")
        mutate(w, "POST", paths[key] + "/reindex")
        assert ask(w, "graph")["status"] == "answered"
        mutate(w, "DELETE", paths.pop(key), version=2)
        assert ask(w, "graph")["status"] == "abstained"
    finally:
        for (tenant, _), route in paths.items():
            meta = client.get(base(tenant) + route, headers=auth[tenant]).json()
            mutate(tenant, "DELETE", route, version=meta["generation"])
    for t in [w, b]:
        assert (
            vectors().count(collection, count_filter=scope(w=t), exact=True).count == 0
        )
        assert (
            graph().execute_query("MATCH (n {w:$w}) RETURN count(n) AS n", w=t)[0][0][
                "n"
            ]
            == 0
        )
    print("Reindex, missing bridge and purge verified")


if __name__ == "__main__":
    main()
