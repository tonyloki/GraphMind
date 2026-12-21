import os
import time
from typing import Literal
from collections import deque, OrderedDict
from threading import Lock
from uuid import UUID

import jwt
from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

from .db import Chunk, Document, Job, active, db, digest, lock, uid, workspaces
from .db import Member, invalidate
from .reason import Changed, answer, citation

app = FastAPI(title="GraphMind", version="1.0")
bearer = HTTPBearer(auto_error=False)


@app.get("/health/live")
def live():
    return {"status": "alive"}


@app.get("/health/ready")
def ready():
    from .health import check

    try:
        check()
    except Exception:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ready"}


def fail(status, code):
    raise HTTPException(status, code)


@app.exception_handler(HTTPException)
@app.exception_handler(RequestValidationError)
async def problem(request, exc):
    status = getattr(exc, "status_code", 422)
    code = getattr(exc, "detail", "invalid_request")
    return JSONResponse(
        dict(
            error=dict(code=code, message=code, retryable=status in (429, 503, 504)),
            request_id=uid(),
        ),
        status_code=status,
    )


@app.exception_handler(OperationalError)
async def storage_error(request, exc):
    return await problem(request, HTTPException(503, "storage_unavailable"))


windows = OrderedDict()
window_lock = Lock()


def quota(w, actor):
    now = time.monotonic()
    with window_lock:
        k = (w, actor)
        times = windows.setdefault(k, deque())
        windows.move_to_end(k)
        while len(windows) > 4096:
            windows.popitem(last=False)
        while times and times[0] < now - 60:
            times.popleft()
        if len(times) >= int(os.getenv("REQUESTS_PER_MINUTE", "300")):
            fail(429, "rate_limited")
        times.append(now)


@app.middleware("http")
async def private(request, call_next):
    if request.method in ("POST", "PUT", "PATCH"):
        max_bytes = (
            20_100_000
            if request.url.path.endswith(("/content", "/documents"))
            else 300000
        )
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or len(length) > 12 or int(length) > max_bytes:
            return await problem(request, HTTPException(413, "invalid_length"))
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


def validate_grant(s, request):
    member = s.get(Member, (request.state.w, request.state.actor))
    if (
        not member
        or member.grant_id != request.state.grant_id
        or member.role != request.state.role
    ):
        fail(401, "revoked")
    if time.time() >= request.state.exp:
        fail(401, "expired")


def authorize(w: UUID, request: Request, token=Depends(bearer)):
    if not token:
        fail(401, "unauthorized")
    try:
        secret = os.environ["JWT_SECRET"]
        if len(secret) < 32:
            raise ValueError
        identity = jwt.decode(
            token.credentials,
            secret,
            algorithms=["HS256"],
            audience="graphmind",
            issuer="graphmind",
            options={"require": ["sub", "exp", "iat", "roles", "jti"]},
        )
    except (jwt.PyJWTError, KeyError, ValueError):
        fail(401, "unauthorized")
    role = identity["roles"].get(str(w))
    if str(w) not in workspaces() or role not in ("admin", "editor", "reader"):
        fail(404, "missing")
    if (
        request.method == "DELETE"
        and role != "admin"
        and request.scope["route"].name != "remove_conversation"
    ):
        fail(403, "forbidden")
    if role == "reader" and (
        request.url.path.endswith("/documents")
        and request.method != "GET"
        or "/jobs/" in request.url.path
        or request.method == "PUT"
        or request.url.path.endswith("/reindex")
    ):
        fail(403, "forbidden")
    quota(str(w), identity["sub"])
    request.state.actor = identity["sub"]
    request.state.exp = identity["exp"]
    request.state.w = str(w)
    request.state.role = role
    request.state.grant_id = identity["jti"]
    with db(str(w)) as s:
        validate_grant(s, request)


router = APIRouter(prefix="/v1/workspaces/{w}", dependencies=[Depends(authorize)])


def receipt(j):
    return dict(
        job_id=j.id,
        document_id=j.doc,
        generation=j.generation,
        kind=j.kind,
        state=j.state,
        stage=j.stage,
        attempt=j.attempt,
        error_code=j.error,
        updated_at=j.updated,
    )


def mutate(request, response, kind, d=None, file=None):
    w = request.state.w
    k = request.headers.get("Idempotency-Key", "")
    if not 1 <= len(k) <= 128 or not k.isascii() or not k.isprintable():
        fail(400, "invalid_key")
    key = digest(repr((request.state.actor, kind, d, k)))
    match = request.headers.get("If-Match")
    raw = name = None
    if file:
        name = (file.filename or "").replace("\\", "/").split("/")[-1][:255]
        raw = file.file.read(20_000_001)
        if len(raw) > 20_000_000:
            fail(413, "too_large")
        if (
            not raw
            or not name.lower().endswith((".pdf", ".txt", ".csv", ".docx"))
            or name.lower().endswith(".pdf") != raw.startswith(b"%PDF-")
        ):
            fail(415, "unsupported_file")
    fingerprint = digest(repr((match, name, digest(raw or b""))))
    with db(w) as s:
        space = lock(s, w)
        validate_grant(s, request)
        j = s.scalar(select(Job).where(Job.w == w, Job.key == key))
        if j:
            if j.request_hash != fingerprint:
                fail(409, "key_conflict")
        else:
            if d:
                doc = s.get(Document, (w, str(d)))
                if not doc or doc.deleted:
                    fail(404, "missing")
                if not match:
                    fail(428, "etag_required")
                if match != f'"{doc.generation}"':
                    fail(412, "changed")
                pending = (
                    Job.w == w,
                    Job.doc == doc.id,
                    Job.state.in_(["queued", "running", "retry_wait"]),
                )
                if kind == "purge":
                    invalidate(s, w, doc.id)
                    doc.deleted = 1
                    doc.active = None
                    space.epoch += 1
                    s.execute(
                        update(Job)
                        .where(*pending)
                        .values(state="superseded", source=None, name=None)
                    )
                elif not doc.active or s.scalar(select(Job.id).where(*pending)):
                    fail(409, "busy")
                doc.generation += 1
            else:
                doc = Document(w=w, id=uid(), generation=1)
                s.add(doc)
            s.flush()
            j = Job(
                w=w,
                id=uid(),
                doc=doc.id,
                generation=doc.generation,
                kind=kind,
                key=key,
                request_hash=fingerprint,
                name=name,
                source=raw,
            )
            s.add(j)
            s.flush()
        response.headers["Location"] = f"/v1/workspaces/{w}/jobs/{j.id}"
        return receipt(j)


@router.post("/documents", status_code=202)
def upload(request: Request, response: Response, file: UploadFile):
    return mutate(request, response, "ingest", file=file)


@router.put("/documents/{d}/content", status_code=202)
def replace(d: UUID, request: Request, response: Response, file: UploadFile):
    return mutate(request, response, "replace", d, file)


@router.post("/documents/{d}/reindex", status_code=202)
def reindex(d: UUID, request: Request, response: Response):
    return mutate(request, response, "reindex", d)


@router.delete("/documents/{d}", status_code=202)
def purge(d: UUID, request: Request, response: Response):
    return mutate(request, response, "purge", d)


@router.get("/jobs/{j}")
def job(j: UUID, request: Request):
    w = request.state.w
    with db(w) as s:
        row = s.get(Job, (w, str(j)))
        if not row:
            fail(404, "missing")
        return receipt(row)


def metadata(d):
    return dict(
        document_id=d.id,
        display_name=d.name,
        revision_id=d.revision,
        build_id=d.active,
        generation=d.generation,
        sha256=d.checksum,
    )


@router.get("/documents")
def documents(
    request: Request, cursor: UUID | None = None, limit: int = Query(25, ge=1, le=100)
):
    w = request.state.w
    with db(w) as s:
        rows = list(
            s.scalars(
                select(Document)
                .where(
                    Document.w == w,
                    Document.deleted == 0,
                    Document.active.is_not(None),
                    Document.id > (str(cursor) if cursor else ""),
                )
                .order_by(Document.id)
                .limit(limit + 1)
            )
        )
        return dict(
            items=[metadata(d) for d in rows[:limit]],
            next_cursor=rows[limit - 1].id if len(rows) > limit else None,
        )


@router.get("/documents/{d}")
def document(d: UUID, request: Request, response: Response):
    w = request.state.w
    with db(w) as s:
        row = s.get(Document, (w, str(d)))
        if not row or row.deleted or not row.active:
            fail(404, "missing")
        response.headers["ETag"] = f'"{row.generation}"'
        return metadata(row)


@router.get("/documents/{d}/revisions/{r}/chunks/{c}")
def excerpt(
    d: UUID,
    r: UUID,
    c: UUID,
    request: Request,
    start_cp: int | None = None,
    end_cp: int | None = None,
):
    w = request.state.w
    with db(w) as s:
        row = s.scalar(
            active(w).where(
                Chunk.doc == str(d), Chunk.revision == str(r), Chunk.id == str(c)
            )
        )
        if not row:
            fail(404, "missing")
        if start_cp is None and end_cp is None:
            return citation(row, 0, len(row.body))
        if (
            start_cp is None
            or end_cp is None
            or not row.start <= start_cp < end_cp <= row.start + len(row.body)
        ):
            fail(422, "range")
        return citation(row, start_cp - row.start, end_cp - row.start)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=8000)
    mode: Literal["vector", "fusion", "graph_raw", "hybrid", "graph", "adaptive"]


@router.post("/answers")
def query(body: Question, request: Request):
    try:
        result = answer(request.state.w, body.question, body.mode)
    except Changed:
        fail(409, "visibility_changed")
    except Exception:
        fail(503, "retrieval_unavailable")
    with db(request.state.w) as s:
        validate_grant(s, request)
    return result


@router.get("/membership")
def membership(request: Request):
    return {
        "workspace": request.state.w,
        "role": request.state.role,
        "actor": request.state.actor,
        "expires": request.state.exp,
    }


@router.get("/members")
def members(request: Request):
    if request.state.role != "admin":
        fail(403, "forbidden")
    w = request.state.w
    with db(w) as s:
        validate_grant(s, request)
        return [
            {"actor": m.id, "role": m.role}
            for m in s.scalars(
                select(Member).where(Member.w == w, Member.role != "revoke")
            )
        ]


@router.delete("/members/{actor}")
def revoke_member(actor: str, request: Request):
    if request.state.role != "admin" or actor == request.state.actor:
        fail(403, "forbidden")
    w = request.state.w
    with db(w) as s:
        space = lock(s, w)
        validate_grant(s, request)
        member = s.get(Member, (w, actor))
        if not member:
            fail(404, "missing")
        member.role = "revoke"
        member.grant_id = uid()
        space.epoch += 1
    return {"revoked": True}


from .resolution import candidates, advisory
from .db import Decision


@router.get("/entities")
def reviews(request: Request):
    if request.state.role != "admin":
        fail(403, "forbidden")
    w = request.state.w
    with db(w) as s:
        validate_grant(s, request)
        return candidates(s, w)


@router.post("/entities/{pair_id}/{action}")
def decide(
    pair_id: str,
    action: Literal["approve", "reject", "rollback", "advice"],
    request: Request,
):
    if request.state.role != "admin":
        fail(403, "forbidden")
    w = request.state.w
    with db(w) as s:
        space = lock(s, w)
        validate_grant(s, request)
        item = next((x for x in candidates(s, w) if x["id"] == pair_id), None)
        if not item:
            fail(404, "missing")
        if action == "advice":
            return {"match": advisory(item)}
        if action == "approve" and (
            item["features"]["blocked"]
            or sorted(item["canonical"]) != list(item["pair"])
        ):
            fail(409, "incompatible")
        a, b = item["pair"]
        for doc in {x["document_id"] for x in item["sources"]}:
            invalidate(s, w, doc)
        s.add(
            Decision(
                w=w,
                left=a,
                right=b,
                action=action,
                actor=request.state.actor,
                evidence={
                    "chunks": [x["chunk_id"] for x in item["sources"]],
                    "features": item["features"],
                },
            )
        )
        space.epoch += 1
        return {"action": action}


from .conversations import register

register(router, Question, validate_grant, query)
from .db import EvaluationRun


class Benchmark(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id: UUID
    dataset: str = Field(max_length=80)
    version: str = Field(max_length=100)
    size: int = Field(ge=1, le=100000)
    embedding: str = Field(max_length=256)
    reranker: str = Field(max_length=256)
    generator: str = Field(max_length=256)
    strategies: dict[
        Literal["vector", "fusion", "graph_raw", "hybrid", "graph", "adaptive"],
        dict[str, float | None | list[str] | list[float]],
    ]


@router.post("/runs", status_code=201)
def import_run(body: Benchmark, request: Request):
    if request.state.role != "admin":
        fail(403, "forbidden")
    w = request.state.w
    report = body.model_dump(mode="json")
    if len(str(report)) > 250000 or not body.strategies:
        fail(422, "invalid_report")
    with db(w) as s:
        lock(s, w)
        validate_grant(s, request)
        if s.get(EvaluationRun, (w, str(body.id))):
            fail(409, "duplicate")
        s.add(
            EvaluationRun(
                w=w, id=str(body.id), actor=request.state.actor, report=report
            )
        )
    return report


@router.get("/runs")
def list_runs(request: Request):
    w = request.state.w
    with db(w) as s:
        validate_grant(s, request)
        return [
            row.report
            for row in s.scalars(
                select(EvaluationRun)
                .where(EvaluationRun.w == w)
                .order_by(EvaluationRun.created.desc())
                .limit(20)
            )
        ]


app.include_router(router)


@app.get("/health")
def health():
    return {"status": "alive"}
