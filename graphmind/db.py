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
    Base.metadata.create_all(engine)
    if pg:
        with engine.begin() as c:
            for table in Base.metadata.sorted_tables:
                t = table.name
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
