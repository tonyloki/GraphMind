"""Use bounded structured references, never stored prose as instructions."""

import re, time
from uuid import UUID
from fastapi import Request, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, delete
from .db import db, lock, Conversation, Message, active, Chunk
from .models import ID


class Title(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(default="New conversation", min_length=1, max_length=100)


def owned(s, request, key):
    thread = s.get(Conversation, (request.state.w, str(key)))
    if not thread or thread.actor != request.state.actor:
        raise HTTPException(404, "missing")
    return thread


def metadata(t):
    return dict(
        id=t.id, title=t.title, updated=t.updated, version=t.version, summary=t.summary
    )


def resolve(question, summary):
    if not summary:
        return question
    ids = summary.get("entities", [])[:8]
    if not ids:
        return question
    if re.search(r"\b(first|second|third|fourth)\b", question, re.I):
        match = re.search(r"\b(first|second|third|fourth)\b", question, re.I)
        n = ["first", "second", "third", "fourth"].index(match[1].lower())
        if "original evidence" in question.lower():
            ids = summary.get("original", ids)
        if n >= len(ids):
            raise HTTPException(422, "unresolved_reference")
        if "original evidence" in question.lower() and summary.get("year"):
            return f"Which contracts of {ids[n]} expire in {summary['year']}?"
        return re.sub(
            r"\b(?:the )?(?:first|second|third|fourth) (?:one|company|entity|organization|result)\b",
            ids[n],
            question,
            flags=re.I,
        )
    return re.sub(
        r"\b(they|them|those(?: parent)? organizations|those companies|it|that acquisition|the previous result|that company|its)\b",
        lambda m: (
            ids[0]
            if m[0].lower() in {"it", "its", "that company"}
            else "each of " + " and ".join(ids)
        ),
        question,
        flags=re.I,
    )


def register(router, Question, validate, query):
    @router.get("/conversations")
    def listing(request: Request):
        w = request.state.w
        with db(w) as s:
            validate(s, request)
            return [
                metadata(t)
                for t in s.scalars(
                    select(Conversation)
                    .where(
                        Conversation.w == w, Conversation.actor == request.state.actor
                    )
                    .order_by(Conversation.updated.desc())
                    .limit(100)
                )
            ]

    @router.post("/conversations", status_code=201)
    def create(body: Title, request: Request):
        w = request.state.w
        with db(w) as s:
            validate(s, request)
            t = Conversation(w=w, actor=request.state.actor, title=body.title)
            s.add(t)
            s.flush()
            return metadata(t)

    @router.get("/conversations/{key}")
    def history(key: UUID, request: Request):
        w = request.state.w
        with db(w) as s:
            lock(s, w)
            validate(s, request)
            t = owned(s, request, key)
            messages = list(
                s.scalars(
                    select(Message)
                    .where(Message.w == w, Message.thread == t.id)
                    .order_by(Message.ordinal.desc())
                    .limit(100)
                )
            )
            return dict(
                **metadata(t),
                messages=[
                    dict(
                        id=m.id,
                        role=m.role,
                        content=m.body,
                        created=m.created,
                        details=m.details,
                    )
                    for m in reversed(messages)
                ],
            )

    @router.patch("/conversations/{key}")
    def rename(key: UUID, body: Title, request: Request):
        w = request.state.w
        with db(w) as s:
            lock(s, w)
            validate(s, request)
            t = owned(s, request, key)
            t.title = body.title
            t.updated = time.time()
            return metadata(t)

    @router.delete("/conversations/{key}")
    def remove_conversation(key: UUID, request: Request, reset: bool = False):
        w = request.state.w
        with db(w) as s:
            lock(s, w)
            validate(s, request)
            t = owned(s, request, key)
            if reset:
                s.execute(delete(Message).where(Message.w == w, Message.thread == t.id))
                t.summary = {}
                t.version += 1
            else:
                s.delete(t)
            return {"reset": reset}

    @router.post("/conversations/{key}/messages")
    def turn(key: UUID, body: Question, request: Request):
        w = request.state.w
        with db(w) as s:
            epoch = lock(s, w).epoch
            validate(s, request)
            t = owned(s, request, key)
            version = t.version
            refs = set(t.summary.get("chunks", []))
            current = {c.id for c in s.scalars(active(w).where(Chunk.id.in_(refs)))}
            rewritten = resolve(body.question, t.summary if refs == current else {})
        result = query(Question(question=rewritten[:8000], mode=body.mode), request)
        with db(w) as s:
            space = lock(s, w)
            validate(s, request)
            t = owned(s, request, key)
            if epoch != space.epoch or version != t.version:
                raise HTTPException(409, "context_changed")
            result["resolved_question"] = rewritten
            entities = list(dict.fromkeys(re.findall(ID, result.get("answer") or "")))[
                :8
            ]
            plan = result.get("plan", {})
            if result.get("answer") and result.get("evidence_paths"):
                ends = [
                    p[-1]["subject" if p[-1]["direction"] < 0 else "object"]
                    for p in result["evidence_paths"]
                ]
                if all(re.fullmatch(ID, k) for k in ends):
                    entities = list(dict.fromkeys(ends))
            initial = plan.get("set_query") and plan.get("years")
            t.summary = {
                "original": entities
                if initial
                else t.summary.get("original", entities),
                "year": plan["years"][0] if initial else t.summary.get("year"),
                "entities": entities,
                "chunks": [c["chunk_id"] for c in result["citations"]],
                "turns": t.summary.get("turns", 0) + 1,
            }
            t.version += 1
            t.updated = time.time()
            if t.title == "New conversation":
                t.title = body.question[:80]
            for pos, (role, content, details) in enumerate(
                [
                    ("user", body.question, {}),
                    ("assistant", result["answer"] or "", result),
                ]
            ):
                s.add(
                    Message(
                        w=w,
                        thread=t.id,
                        role=role,
                        ordinal=2 * version + pos,
                        body=content,
                        details=details,
                    )
                )
            return result
