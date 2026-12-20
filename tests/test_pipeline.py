import os
import secrets
import tempfile
import time
import uuid
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

W, B = [str(uuid.uuid4()) for _ in range(2)]
root = tempfile.TemporaryDirectory()
secret = secrets.token_hex(32)
os.environ.update(
    WORKSPACES=W + "," + B,
    JWT_SECRET=secret,
    DATABASE_URL="sqlite:///" + Path(root.name).as_posix() + "/test.db",
)
for key in [
    "EXTRACT_MODEL",
    "PLAN_MODEL",
    "VERIFY_MODEL",
    "GENERATE_MODEL",
    "QDRANT_URL",
    "NEO4J_URI",
]:
    os.environ.pop(key, None)
from graphmind.api import app
from graphmind.db import engine, init, grant
from graphmind.parser import parse
from graphmind.reason import answer
from graphmind.worker import run


grants = {}


def headers(w=W, role="admin"):
    if (w, role) not in grants:
        grants[w, role] = grant(w, role, role)
    now = int(time.time())
    token = jwt.encode(
        dict(
            sub=role,
            jti=grants[w, role],
            roles={w: role},
            iat=now,
            exp=now + 900,
            aud="graphmind",
            iss="graphmind",
        ),
        secret,
        algorithm="HS256",
    )
    return {"Authorization": "Bearer " + token, "Idempotency-Key": str(uuid.uuid4())}


client = TestClient(app)
base = "/v1/workspaces/" + W
docs = base + "/documents"


def teardown_module():
    engine.dispose()
    root.cleanup()


def test_isolation():
    init()
    assert client.get(docs).status_code == 401
    assert client.get(docs, headers=headers(B)).status_code == 404
    assert (
        client.post(
            docs, headers=headers(role="reader"), files={"file": ("x.txt", b"x")}
        ).status_code
        == 403
    )
    assert parse("Café".encode(), False) == ["Café"]


def upload(body):
    h = headers()
    files = {"file": ("supply.txt", body)}
    r = client.post(docs, headers=h, files=files)
    assert r.status_code == 202, r.text
    assert (
        client.post(docs, headers=h, files=files).json()["job_id"] == r.json()["job_id"]
    )
    assert run(W)
    j = client.get(r.headers["location"], headers=h).json()
    assert j["state"] == "succeeded", j
    return docs + "/" + j["document_id"]


def test_pipeline(monkeypatch):
    monkeypatch.setenv("QDRANT_URL", ":memory:")
    init()
    a = upload("ORG-42 supplies PART-7.")
    b = upload("ORG-42 is based in Chennai.")
    q = "Where is the company that supplies PART-7 based?"
    for mode in ["vector", "hybrid", "graph", "adaptive"]:
        result = answer(W, q, mode)
        assert result["citations"], result
        assert result["status"] == "answered"
        assert result["claims"][-1]["premise_ids"] == ["1", "2"]
        if mode == "graph":
            assert result["hops"] >= 2
            assert "Chennai" in result["answer"]
    assert answer(B, q, "graph")["status"] == "abstained"
    r = client.post(
        base + "/answers",
        headers=headers(role="reader"),
        json={"question": q, "mode": "adaptive"},
    )
    assert r.status_code == 200, r.text
    for c in r.json()["citations"]:
        path = (
            docs
            + "/"
            + c["document_id"]
            + "/revisions/"
            + c["revision_id"]
            + "/chunks/"
            + c["chunk_id"]
        )
        assert (
            client.get(path, headers=headers()).json()["quote_digest"]
            == c["quote_digest"]
        )
    old = client.get(a, headers=headers()).json()
    h = {**headers(), "If-Match": '"1"'}
    assert client.post(a + "/reindex", headers=h).status_code == 202
    assert run(W)
    new = client.get(a, headers=headers()).json()
    assert (
        old["revision_id"] == new["revision_id"] and old["build_id"] != new["build_id"]
    )
    assert client.delete(a, headers=h).status_code == 412
    assert client.delete(a, headers={**headers(), "If-Match": '"2"'}).status_code == 202
    assert client.get(a, headers=headers()).status_code == 404
    assert answer(W, q, "graph")["status"] == "abstained"
    assert run(W)
    assert client.get(b, headers=headers()).status_code == 200


def test_replacement_and_invalid_input(monkeypatch):
    init()
    doc = upload("NODE-3 owns NODE-5.")
    h = {**headers(), "If-Match": '"1"'}
    assert (
        client.put(
            doc + "/content",
            files={"file": ("v2.txt", "NODE-4 owns NODE-6.")},
            headers=h,
        ).status_code
        == 202
    )
    assert run(W)
    assert client.get(doc, headers=headers()).json()["generation"] == 2
    r = client.post(docs, headers=headers(), files={"file": ("bad.txt", b"\x00")})
    assert run(W)
    assert (
        client.get(r.headers["location"], headers=headers()).json()["state"] == "failed"
    )
    assert client.get(doc, headers=headers(B)).status_code == 404


def test_revocation():
    init()
    h = headers(role="editor")
    assert client.get(docs, headers=h).status_code == 200
    grant(W, "editor", "revoke")
    assert client.get(docs, headers=h).status_code == 401
