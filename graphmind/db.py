import hashlib
import os
import time
import uuid
from contextlib import contextmanager

from sqlalchemy import (
    JSON,
    Column,
    Float,
    ForeignKeyConstraint,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    select,
    text,
)
from sqlalchemy.orm import Session, declarative_base

env = os.getenv
engine = create_engine(
    env("DATABASE_URL", "sqlite:///graphmind.db"), pool_pre_ping=True
)
pg = engine.dialect.name == "postgresql"
Base = declarative_base()


def uid():
    return str(uuid.uuid4())


def digest(data):
    return hashlib.sha256(
        data if isinstance(data, bytes) else data.encode()
    ).hexdigest()


class Scoped:
    w = Column(String, primary_key=True)
    id = Column(String, primary_key=True, default=uid)


class Workspace(Scoped, Base):
    __tablename__ = "workspaces"
    epoch = Column(Integer, default=0)


class Member(Scoped, Base):
    __tablename__ = "members"
    role = Column(String, nullable=False)
    grant_id = Column(String, nullable=False)


def grant(w, actor, role):
    with db(w) as s:
        space = lock(s, w)
        m = s.get(Member, (w, actor))
        if not m:
            m = Member(w=w, id=actor)
            s.add(m)
        m.role = role
        m.grant_id = uid()
        space.epoch += 1
        return m.grant_id


class Document(Scoped, Base):
    __tablename__ = "documents"
    name = Column(Text)
    active = Column(String)
    revision = Column(String)
    generation = Column(Integer, default=1)
    deleted = Column(Integer, default=0)
    original = Column(LargeBinary)
    checksum = Column(String)
    profile = Column(String)


class Job(Scoped, Base):
    __tablename__ = "jobs"
    doc = Column(String, nullable=False)
    generation = Column(Integer)
    kind = Column(String)
    state = Column(String, default="queued")
    stage = Column(String, default="pending")
    attempt = Column(Integer, default=0)
    updated = Column(Float, default=time.time)
    key = Column(String)
    request_hash = Column(String)
    source = Column(LargeBinary)
    name = Column(Text)
    error = Column(String)
    lease = Column(String)
    __table_args__ = (
        UniqueConstraint("w", "key"),
        ForeignKeyConstraint(["w", "doc"], ["documents.w", "documents.id"]),
    )


class Chunk(Scoped, Base):
    __tablename__ = "chunks"
    doc = Column(String, index=True)
    build = Column(String, index=True)
    revision = Column(String)
    page = Column(Integer)
    start = Column(Integer)
    body = Column(Text)
    vector = Column(JSON)
    facts = Column(JSON)
    length = Column(Integer)
    __table_args__ = (
        ForeignKeyConstraint(["w", "doc"], ["documents.w", "documents.id"]),
    )


class Mention(Scoped, Base):
    __tablename__ = "mentions"
    chunk = Column(String, index=True, nullable=False)
    name = Column(Text, nullable=False)
    key = Column(String, index=True, nullable=False)
    entity = Column(String, index=True, nullable=False)
    aliases = Column(JSON, nullable=False)
    kind = Column(String)
    predicates = Column(JSON)
    __table_args__ = (
        ForeignKeyConstraint(
            ["w", "chunk"], ["chunks.w", "chunks.id"], ondelete="CASCADE"
        ),
    )


class Decision(Scoped, Base):
    __tablename__ = "identity_decisions"
    left = Column(String, nullable=False)
    right = Column(String, nullable=False)
    action = Column(String, nullable=False)
    actor = Column(String, nullable=False)
    stamp = Column(Float, default=time.time)
    evidence = Column(JSON, nullable=False)


class EvaluationRun(Scoped, Base):
    __tablename__ = "evaluation_runs"
    actor = Column(String, nullable=False)
    created = Column(Float, default=time.time)
    report = Column(JSON, nullable=False)


class Conversation(Scoped, Base):
    __tablename__ = "conversations"
    actor = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    summary = Column(JSON, nullable=False, default=dict)
    updated = Column(Float, default=time.time, index=True)
    version = Column(Integer, default=0)


class Message(Scoped, Base):
    __tablename__ = "messages"
    thread = Column(String, index=True, nullable=False)
    role = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    details = Column(JSON, nullable=False, default=dict)
    created = Column(Float, default=time.time)
    ordinal = Column(Integer, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(
            ["w", "thread"], ["conversations.w", "conversations.id"], ondelete="CASCADE"
        ),
        UniqueConstraint("w", "thread", "ordinal"),
    )


def invalidate(s, w, doc):
    from sqlalchemy import delete

    # Later turns can refer to earlier evidence indirectly. Clear affected threads together.
    ids = {
        m.thread
        for m in s.scalars(
            select(Message).where(Message.w == w, Message.role == "assistant")
        )
        if any(hit["document_id"] == doc for hit in m.details.get("retrieval", []))
    }
    for key in ids:
        thread = s.get(Conversation, (w, key))
        thread.summary = {}
        thread.version += 1
        s.execute(delete(Message).where(Message.w == w, Message.thread == key))


class Posting(Scoped, Base):
    __tablename__ = "postings"
    chunk = Column(String, index=True)
    term = Column(String, index=True)
    freq = Column(Integer)
    __table_args__ = (
        ForeignKeyConstraint(
            ["w", "chunk"], ["chunks.w", "chunks.id"], ondelete="CASCADE"
        ),
    )


if not pg:

    @event.listens_for(engine, "connect")
    def constraints(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")


def init():
    with engine.begin() as c:
        if pg:
            # Serialize schema creation. Readers need no exclusive locks on an
            # already initialized database when provisioning another workspace.
            c.execute(text("SELECT pg_advisory_xact_lock(7389446172)"))
        Base.metadata.create_all(c)
        if pg:
            policy = "((w)::text = current_setting('app.workspace'::text, true))"
            for table in Base.metadata.sorted_tables:
                t = table.name
                configured = c.scalar(
                    text("""
                    SELECT EXISTS (
                      SELECT 1 FROM pg_class r
                      JOIN pg_namespace n ON n.oid=r.relnamespace
                      JOIN pg_policies p ON p.schemaname=n.nspname AND p.tablename=r.relname
                      WHERE r.oid=to_regclass(:table) AND r.relrowsecurity AND r.relforcerowsecurity
                        AND p.policyname='tenant' AND p.cmd='ALL'
                        AND p.roles=ARRAY['public']::name[] AND p.permissive='PERMISSIVE'
                        AND p.qual=:policy AND p.with_check=:policy
                    )
                """),
                    {"table": t, "policy": policy},
                )
                if configured:
                    continue
                c.execute(text(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY"))
                c.execute(text(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY"))
                c.execute(text(f"DROP POLICY IF EXISTS tenant ON {t}"))
                c.execute(
                    text(
                        f"CREATE POLICY tenant ON {t} USING (w=current_setting('app.workspace',true)) WITH CHECK (w=current_setting('app.workspace',true))"
                    )
                )
    for w in workspaces():
        with db(w) as s:
            if not s.get(Workspace, (w, w)):
                s.add(Workspace(w=w, id=w))


def workspaces():
    return [
        str(uuid.UUID(w.strip())) for w in env("WORKSPACES", "").split(",") if w.strip()
    ]


@contextmanager
def db(w):
    if w not in workspaces():
        raise PermissionError
    with Session(engine, expire_on_commit=False) as s, s.begin():
        if pg:
            s.execute(text("SELECT set_config('app.workspace', :w, true)"), {"w": w})
        yield s


def lock(s, w):
    return s.scalar(
        select(Workspace).where(Workspace.w == w, Workspace.id == w).with_for_update()
    )


def active(w):
    return (
        select(Chunk)
        .join(
            Document,
            (Chunk.doc == Document.id)
            & (Chunk.w == Document.w)
            & (Chunk.build == Document.active),
        )
        .where(Chunk.w == w, Document.deleted == 0)
    )


if __name__ == "__main__":
    init()
