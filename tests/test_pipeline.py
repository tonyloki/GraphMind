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


def test_formats_and_persistence():
    import io
    from docx import Document as Word
    from reportlab.pdfgen.canvas import Canvas
    from graphmind.db import active, db, Chunk

    init()
    docx = io.BytesIO()
    doc = Word()
    doc.add_paragraph("PLANT-8 manufactures BOX-9.")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "Warehouse"
    doc.save(docx)
    pdf = io.BytesIO()
    c = Canvas(pdf)
    c.drawString(80, 750, "Page one.")
    c.showPage()
    c.drawString(80, 750, "PLANT-8 is located in London.")
    c.save()
    for name, raw, expected, page in [
        ("a.docx", docx.getvalue(), "Warehouse", None),
        ("a.pdf", pdf.getvalue(), "London", 2),
        ("a.csv", b'name,city\nAcme,"London, UK"', "city=London, UK", None),
    ]:
        r = client.post(docs, headers=headers(), files={"file": (name, raw)})
        assert r.status_code == 202
        engine.dispose()
        assert run(W)
        engine.dispose()
        with db(W) as s:
            chunks = list(
                s.scalars(active(W).where(Chunk.doc == r.json()["document_id"]))
            )
            assert any(expected in row.body and row.page == page for row in chunks)
    assert (
        client.post(
            docs, headers=headers(), files={"file": ("a.docx", b"not a zip")}
        ).status_code
        == 202
    )
    assert run(W)


def test_provider_down(monkeypatch):
    init()
    upload("LAB-8 owns NODE-3.")
    monkeypatch.setenv("GENERATE_MODEL", "unavailable")
    monkeypatch.setenv("VERIFY_MODEL", "unavailable")
    monkeypatch.setenv("GENERATE_URL", "http://127.0.0.1:1/chat")
    monkeypatch.delenv("CHAT_KEY", raising=False)
    monkeypatch.delenv("GENERATE_KEY", raising=False)
    r = client.post(
        base + "/answers",
        headers=headers(),
        json={"mode": "vector", "question": "Who owns NODE-3?"},
    )
    assert r.status_code == 503 and "answer" not in r.json()


def test_authority_down(monkeypatch):
    import graphmind.db as store
    from sqlalchemy import create_engine

    init()
    h = headers()
    offline = create_engine(
        "postgresql+psycopg://127.0.0.1:1/missing", connect_args={"connect_timeout": 2}
    )
    with monkeypatch.context() as m:
        m.setattr(store, "engine", offline)
        r = client.get(docs, headers=h)
        assert (
            r.status_code == 503 and r.json()["error"]["code"] == "storage_unavailable"
        )
    offline.dispose()
    assert client.get(docs, headers=h).status_code == 200


def test_admin_revoke():
    init()
    grants[W, "editor"] = grant(W, "editor", "editor")
    h = headers(role="editor")
    assert client.get(base + "/members", headers=h).status_code == 403
    assert client.delete(base + "/members/editor", headers=headers()).status_code == 200
    assert client.get(docs, headers=h).status_code == 401


def test_three_hop_and_lost_lease():
    from graphmind.db import Job, db

    init()
    upload("VENDOR-2 supplies DEVICE-5.")
    upload("CORP-11 owns VENDOR-2.")
    r = client.post(
        docs,
        headers=headers(),
        files={"file": ("office.txt", "CORP-11 is based in Madrid.")},
    )
    with db(W) as s:
        j = s.get(Job, (W, r.json()["job_id"]))
        j.state = "running"
        j.updated = 0
        j.lease = str(uuid.uuid4())
    assert run(W)
    q = "Where is the owner of the supplier of DEVICE-5 based?"
    result = answer(W, q, "adaptive")
    assert result["status"] == "answered" and "Madrid" in result["answer"]
    assert max(map(len, result["paths"])) == 3
    assert result["rewrites"]
    assert len(result["claims"][-1]["citation_ids"]) == 3
    assert (
        answer(W, q.replace("DEVICE-5", "DEVICE-6"), "graph")["status"] == "abstained"
    )


def test_identity_review():
    from graphmind.resolution import normalize

    assert normalize("  Acme, Corp. ") == normalize("ACME Corporation")
    init()
    upload("Northern Atlas Corporation supplies WIDGET-77.")
    upload("Northern Atlas Corp is based in Dublin.")
    q = "Where is the supplier of WIDGET-77 based?"
    assert answer(W, q, "graph")["status"] == "abstained"
    assert (
        client.get(base + "/entities", headers=headers(role="reader")).status_code
        == 403
    )
    choices = client.get(base + "/entities", headers=headers()).json()
    item = next(
        x
        for x in choices
        if "Northern Atlas Corp" in x["names"]
        and "Northern Atlas Corporation" in x["names"]
    )
    assert item["status"] == "review"
    url = base + "/entities/" + item["id"]
    assert client.post(url + "/approve", headers=headers(B)).status_code == 404
    assert client.post(url + "/approve", headers=headers()).status_code == 200
    assert "Dublin" in answer(W, q, "graph")["answer"]
    assert client.post(url + "/rollback", headers=headers()).status_code == 200
    assert answer(W, q, "graph")["status"] == "abstained"
    assert client.post(url + "/reject", headers=headers()).status_code == 200


def test_thread():
    init()
    h = headers()
    file = upload("DEPT-33 owns ASSET-12.")
    upload("DEPT-33 is based in Vienna.")
    route = base + "/conversations"
    t = client.post(route, headers=h, json={}).json()
    url = route + "/" + t["id"]
    assert client.get(url, headers=headers(role="reader")).status_code == 404
    assert client.get(url, headers=headers(B)).status_code == 404

    def ask(q):
        r = client.post(
            url + "/messages", headers=h, json=dict(question=q, mode="graph")
        )
        assert r.status_code == 200, r.text
        return r.json()

    assert ask("Who owns ASSET-12?")["status"] == "answered"
    engine.dispose()
    assert "Vienna" in ask("Where is it based?")["answer"]
    assert len(client.get(url, headers=h).json()["messages"]) == 4
    assert (
        client.patch(url, headers=h, json={"title": "Research"}).json()["title"]
        == "Research"
    )
    assert (
        client.delete(file, headers={**headers(), "If-Match": '"1"'}).status_code == 202
    )
    assert not client.get(url, headers=h).json()["messages"]
    assert run(W)
    assert client.delete(url + "?reset=true", headers=h).status_code == 200
    assert client.delete(url, headers=h).status_code == 200
    assert client.get(url, headers=h).status_code == 404


def test_runs_and_reader_permissions(monkeypatch):
    import json

    init()
    h = headers(role="reader")
    t = client.post(base + "/conversations", headers=h, json={}).json()
    assert (
        client.delete(base + "/conversations/" + t["id"], headers=h).status_code == 200
    )
    assert (
        client.delete(base + "/documents/" + str(uuid.uuid4()), headers=h).status_code
        == 403
    )
    url = base + "/runs"
    data = json.loads(Path("benchmarks/results/test/summary.json").read_text())
    assert client.post(url, json=data, headers=h).status_code == 403
    assert (
        client.post(url, json={**data, "size": 0}, headers=headers()).status_code == 422
    )
    assert client.post(url, json=data, headers=headers()).status_code == 201
    assert client.post(url, json=data, headers=headers()).status_code == 409
    assert client.get(url, headers=h).json()[0]["id"] == data["id"]
    assert client.get(url.replace(W, B), headers=headers(B)).json() == []
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "1")
    assert client.get(url, headers=h).status_code == 429


def test_plural_followups():
    init()
    for text in [
        "CO-11 has a contract expiring in 2028.",
        "CO-12 has a contract expiring in 2028.",
        "CO-13 has a contract expiring in 2027.",
        "GROUP-5 owns CO-11.",
        "GROUP-6 owns CO-12.",
        "BUY-1 acquired GROUP-5.",
        "BUY-2 acquired GROUP-6.",
    ]:
        upload(text)
    root = base + "/conversations"
    h = headers()
    url = root + "/" + client.post(root, headers=h, json={}).json()["id"]
    for q, ids in [
        ("Which companies have contracts expiring in 2028?", ["CO-11", "CO-12"]),
        ("Which of them have parent organizations?", ["GROUP-5", "GROUP-6"]),
        ("Who acquired those parent organizations?", ["BUY-1", "BUY-2"]),
        ("Show me the original evidence for the second company.", ["CO-12"]),
    ]:
        r = (
            client.post(
                url + "/messages", headers=h, json={"question": q, "mode": "graph"}
            )
            .raise_for_status()
            .json()
        )
        assert r["status"] == "answered" and all(i in r["answer"] for i in ids), (
            r["resolved_question"],
            r["answer"],
            r["plan"],
        )
        assert len(r["citations"]) == len(ids)


def test_readiness():

    init()
    c = TestClient(app)
    assert c.get("/health/live").json() == {"status": "alive"}
    assert c.get("/health/ready").json() == {"status": "ready"}
