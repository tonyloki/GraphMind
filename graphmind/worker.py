import json
import logging
import os
import subprocess
import sys
import time
from collections import Counter

from sqlalchemy import delete, or_, select, update

from .db import Chunk, Document, Job, Posting, db, digest, lock, uid, workspaces
from .db import invalidate
from .resolution import mentions
from .index import cleanup, project
from .models import PROFILE, embed, extract, tokens


def split_pages(data, name):
    pdf = name.lower().endswith(".pdf")
    pages = json.loads(
        subprocess.run(
            [
                sys.executable,
                "-I",
                os.path.join(os.path.dirname(__file__), "parser.py"),
                name.lower().rsplit(".", 1)[-1],
            ],
            input=data,
            timeout=50,
            capture_output=True,
            check=True,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper() in ("SYSTEMROOT", "PATH", "TEMP", "TMP")
            },
        ).stdout
    )
    base = 0
    for page, body in enumerate(pages, 1):
        pos = 0
        while pos < len(body):
            end = min(pos + 800, len(body))
            if end < len(body):
                cut = max(
                    body.rfind(x, pos + 400, end) for x in [". ", "\n", "! ", "? "]
                )
                if cut >= 0:
                    end = cut + 1
            if body[pos:end].strip():
                yield page if pdf else None, base + pos, body[pos:end]
            if end == len(body):
                break
            pos = end - 90
        base += len(body) + 1


def build(w, j, b):
    result = []
    for page, start, body in split_pages(j.source, j.name):
        result.append(
            Chunk(
                w=w,
                id=uid(),
                build=b,
                doc=j.doc,
                revision=j.revision,
                page=page,
                start=start,
                body=body,
                length=len(tokens(body)),
                facts=extract(body),
            )
        )
    if not result:
        raise ValueError
    for i in range(0, len(result), 64):
        batch = result[i : i + 64]
        for c, v in zip(batch, embed([c.body for c in batch]), strict=True):
            c.vector = v
        project(w, batch)
    return result


def run(w):
    with db(w) as s:
        lock(s, w)
        j = s.scalar(
            select(Job)
            .where(
                Job.w == w,
                or_(
                    Job.state == "queued",
                    (Job.state == "retry_wait") & (Job.updated < time.time() - 15),
                    (Job.state == "running") & (Job.updated < time.time() - 3600),
                ),
            )
            .order_by(Job.updated)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not j:
            return False
        d = s.get(Document, (w, j.doc))
        previous = j.lease
        j.state = "running"
        j.stage = "cleanup" if j.kind == "purge" else "index"
        j.attempt += 1
        j.updated = time.time()
        j.lease = b = uid()
        j.revision = d.revision if j.kind == "reindex" else uid()
        if j.kind == "reindex":
            j.source, j.name = d.original, d.name
        if j.kind == "purge":
            targets = set(
                s.scalars(
                    select(Job.lease).where(
                        Job.w == w, Job.doc == d.id, Job.lease.is_not(None)
                    )
                )
            )
            if d.active:
                targets.add(d.active)
    try:
        if previous:
            cleanup(w, j.doc, previous)
        if j.kind == "purge":
            for target in targets:
                cleanup(w, j.doc, target)
            chunks = []
        else:
            chunks = build(w, j, b)
        with db(w) as s:
            space = lock(s, w)
            current = s.get(Job, (w, j.id))
            d = s.get(Document, (w, j.doc))
            stale = current.lease != b or d.generation != j.generation
            if not stale:
                old = d.active
                if old:
                    invalidate(s, w, d.id)
                s.execute(delete(Chunk).where(Chunk.w == w, Chunk.doc == d.id))
                if chunks:
                    s.add_all(chunks)
                    s.flush()
                    for c in chunks:
                        s.add_all(mentions(c))
                        s.add_all(
                            Posting(w=w, chunk=c.id, term=t, freq=f)
                            for t, f in Counter(tokens(c.body)).items()
                            if len(t) <= 200
                        )
                    d.name, d.original, d.revision, d.active, d.profile, d.checksum = (
                        j.name,
                        j.source,
                        j.revision,
                        b,
                        PROFILE,
                        digest(j.source),
                    )
                else:
                    d.active = d.original = d.checksum = d.name = d.revision = None
                    s.execute(
                        update(Job)
                        .where(Job.w == w, Job.doc == d.id)
                        .values(source=None, name=None)
                    )
                space.epoch += 1
                current.state = "succeeded"
                current.stage = "complete"
                current.source = current.name = current.error = None
                current.updated = time.time()
            elif current.lease == b:
                current.state = "superseded"
        if stale:
            cleanup(w, j.doc, b)
        elif old and chunks:
            try:
                cleanup(w, j.doc, old)
            except Exception:
                logging.warning("Retired projection pending reconciliation %s", old)
    except Exception as exc:
        logging.error("Job %s failed: %s", j.id, type(exc).__name__)
        with db(w) as s:
            lock(s, w)
            cur = s.get(Job, (w, j.id))
            if cur.lease == b and cur.state == "running":
                invalid = isinstance(exc, subprocess.CalledProcessError)
                cur.error = "invalid_document" if invalid else "index_failure"
                cur.state = "failed" if invalid or cur.attempt >= 3 else "retry_wait"
                cur.updated = time.time()
    return True


if __name__ == "__main__":
    while True:
        for workspace in workspaces():
            try:
                run(workspace)
            except Exception as error:
                logging.error("Worker storage failure %s", type(error).__name__)
                time.sleep(5)
        time.sleep(1)
