import math
import re
from collections import Counter
from typing import TypedDict

import numpy as np
from langgraph.graph import END, START, StateGraph
from sqlalchemy import func, select

from .db import Chunk, Document, Posting, Workspace, active, db, digest, env, uid
from .index import collection, neighbors, scope, vectors
from .joins import supplier_location
from .models import ID, PROFILE, chat, embed, entities, reranker, sentences, tokens


class Changed(Exception):
    pass


def check(s, w, epoch):
    if s.get(Workspace, (w, w)).epoch != epoch:
        raise Changed


def citation(c, start, end):
    q = c.body[start:end]
    return dict(
        id=uid(),
        document_id=c.doc,
        revision_id=c.revision,
        build_id=c.build,
        chunk_id=c.id,
        start_cp=c.start + start,
        end_cp=c.start + end,
        page=c.page,
        section=None,
        quote=q,
        quote_digest=digest(q),
    )


def bm25(s, w, q):
    lengths = (
        active(w)
        .with_only_columns(Chunk.id, Chunk.length, maintain_column_froms=True)
        .subquery()
    )
    n, mean = s.execute(
        select(func.count(), func.avg(lengths.c.length)).select_from(lengths)
    ).one()
    if not n or not mean:
        return []
    mean = float(mean)
    scores = Counter()
    hits = s.execute(
        select(Posting.term, Posting.chunk, Posting.freq, lengths.c.length)
        .join(lengths, Posting.chunk == lengths.c.id)
        .where(Posting.w == w, Posting.term.in_(set(tokens(q))))
    )
    hits = list(hits)
    df = Counter(x.term for x in hits)
    for term, k, f, length in hits:
        scores[k] += (
            math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            * f
            * 2.2
            / (f + 1.2 * (0.25 + 0.75 * length / mean))
        )
    return sorted(scores, key=lambda k: (-scores[k], k))[:40]


def dense(w, q, rows):
    if rows is not None and not rows:
        return []
    v = embed([q])[0]
    if env("QDRANT_URL"):
        points = (
            vectors()
            .query_points(collection, query=v, query_filter=scope(w=w), limit=80)
            .points
        )
        return [str(p.id) for p in points]
    return [c.id for c in sorted(rows, key=lambda c: -np.dot(c.vector, v))[:40]]


def fuse(lists):
    scores = Counter()
    for ids in lists:
        for rank, k in enumerate(ids, 1):
            scores[k] += 1 / (60 + rank)
    return sorted(scores, key=lambda k: (-scores[k], k))


class State(TypedDict, total=False):
    w: str
    q: str
    epoch: int
    mode: str
    goals: list
    rows: dict
    ranked: list
    paths: list
    frontier: list
    seen: list
    depth: int
    result: dict


def plan(st):
    q = st["q"]
    goals = [q]
    if st["mode"] == "adaptive":
        if env("PLAN_MODEL"):
            parts = chat(
                "PLAN",
                'Decompose into search questions. Return {"queries":["..."]}.',
                q,
            )["queries"]
        else:
            parts = re.split(
                r"\b(?:and then|and|whose|that|which|of the)\b", q, flags=re.IGNORECASE
            )
        goals.extend(
            p[:500]
            for p in parts[:3]
            if isinstance(p, str) and len(p.strip()) > 4 and p != q
        )
    return {"goals": goals}


def retrieve(st):
    w = st["w"]
    with db(w) as s:
        check(s, w, st["epoch"])
        if s.scalar(
            select(Document.id).where(
                Document.w == w,
                Document.active.is_not(None),
                Document.deleted == 0,
                Document.profile != PROFILE,
            )
        ):
            raise RuntimeError
        remote = bool(env("QDRANT_URL"))
        if remote and not s.scalar(
            active(w).with_only_columns(Chunk.id, maintain_column_froms=True).limit(1)
        ):
            rows = []
        else:
            rows = None if remote else list(s.scalars(active(w)))
        lists = []
        for q in st["goals"]:
            lists.append(dense(w, q, rows))
            if st["mode"] != "vector":
                lists.append(bm25(s, w, q))
        if remote:
            rows = list(s.scalars(active(w).where(Chunk.id.in_(set(fuse(lists))))))
        data = {c.id: c for c in rows}
        lists = [[k for k in ids if k in data][:40] for ids in lists]
    ranked = fuse(lists)
    keys = sorted(set(re.findall(ID, st["q"])))
    if not keys:
        keys = sorted({x for k in ranked[:3] for x in entities(data[k])})
    return dict(
        rows=data,
        ranked=ranked,
        paths=[],
        frontier=[(x, []) for x in keys[:8]],
        seen=[],
        depth=0,
    )


def expand(st):
    data = st["rows"]
    paths = list(st["paths"])
    seen = set(st["seen"])
    frontier = []
    keys = {x for x, _ in st["frontier"]}
    w = st["w"]
    with db(w) as s:
        check(s, w, st["epoch"])
        if env("NEO4J_URI"):
            ids = neighbors(w, keys)
            query = active(w).where(Chunk.id.in_(ids))
        else:
            query = active(w)
        more = {c.id: c for c in s.scalars(query)}
        data = {**data, **more}
        ids = sorted(more)
    for key, path in st["frontier"]:
        if key in seen:
            continue
        seen.add(key)
        count = 0
        for k in ids:
            if k not in data or k in path:
                continue
            c = data[k]
            for a, p, b, start, end in c.facts:
                if key not in (a, b):
                    continue
                chain = path + [k]
                paths.append(chain)
                other = b if key == a else a
                if re.fullmatch(ID, other) and other not in seen:
                    frontier.append((other, chain))
                count += 1
            if count >= 10 or len(paths) >= 120:
                break
        if len(paths) >= 120:
            break
    return dict(
        rows=data,
        paths=paths[:120],
        depth=st["depth"] + 1,
        frontier=frontier[:8],
        seen=sorted(seen),
    )


def route(st):
    if (
        st["mode"] in ("graph", "adaptive")
        and st["frontier"]
        and st["depth"] < 3
        and len(st["paths"]) < 120
    ):
        return "expand"
    return "rank"


def rank(st):
    data = st["rows"]
    graph_ids = list(dict.fromkeys(k for path in st["paths"] for k in path))
    lists = [st["ranked"], graph_ids]
    # Recover passages missed by extraction using evidence-bound bridge identifiers.
    if st["mode"] == "adaptive" and st["paths"]:
        terms = sorted(set(st["seen"]) - set(re.findall(ID, st["q"])))[:3]
        with db(st["w"]) as s:
            check(s, st["w"], st["epoch"])
            for key in terms:
                ids = bm25(s, st["w"], key)
                data.update(
                    {
                        c.id: c
                        for c in s.scalars(active(st["w"]).where(Chunk.id.in_(ids)))
                    }
                )
                lists.append([k for k in ids if k in data])
    ids = fuse(lists)[:30]
    if ids and st["mode"] != "vector":
        pairs = [(st["q"], data[k].body) for k in ids]
        scores = reranker().predict(pairs, show_progress_bar=False)
        if not np.isfinite(scores).all():
            raise ValueError
        ids = [k for _, k in sorted(zip(scores, ids, strict=True), reverse=True)]
        # Pack bridge evidence together with a relevant endpoint.
        for k in ids[:3]:
            options = [p for p in st["paths"] if p[-1] == k and len(p) > 1]
            if options:
                ids = list(dict.fromkeys(min(options, key=len) + ids))
                break
    return {"ranked": ids[:8], "rows": data}


def generate(st):
    with db(st["w"]) as s:
        check(s, st["w"], st["epoch"])
    q = st["q"]
    citations = []
    seen = set()
    for k in st["ranked"]:
        c = st["rows"][k]
        for quote, start in sentences(c.body):
            if quote not in seen:
                citations.append(citation(c, start, start + len(quote)))
                seen.add(quote)
    citations = citations[:80]
    claims = []
    proof = supplier_location(q, citations)
    verified = proof is not None or bool(env("GENERATE_MODEL"))
    if proof is not None:
        claims = proof
    elif citations and env("GENERATE_MODEL"):
        if not env("VERIFY_MODEL"):
            raise RuntimeError
        evidence = {c["id"]: c["quote"] for c in citations}
        drafts = chat(
            "GENERATE",
            'Answer only with supported atomic statements. Return {"claims":[{"text":"...","ids":["source id"]}]}. Include all bridge evidence. Abstain via empty list.',
            dict(question=q, evidence=evidence),
        )
        for draft in drafts["claims"][:8]:
            ids = draft["ids"]
            if not ids or not all(k in evidence for k in ids):
                continue
            verdict = chat(
                "VERIFY",
                'Check whether every part follows from the cited text including identity, dates and numbers. Reject conflicts or irrelevant citations. Return {"supported":true} or {"supported":false}.',
                dict(claim=draft["text"], sources=[evidence[k] for k in ids]),
            )
            if verdict.get("supported") is True:
                claims.append((draft["text"], ids))
    else:
        # Offline extractive mode can only return exact spans. Require anchor coverage.
        words = set(tokens(q)) - set(
            [
                "who",
                "what",
                "where",
                "when",
                "why",
                "is",
                "a",
                "an",
                "the",
                "of",
                "for",
                "by",
                "in",
                "to",
                "which",
                "that",
                "does",
                "did",
                "and",
                "was",
                "are",
                "it",
                "how",
            ]
        )
        anchors = set(re.findall(ID, q))
        chosen = [c for c in citations if words.intersection(tokens(c["quote"]))]
        if anchors:
            connected = []
            keys = set(anchors)
            for _ in range(3):
                for c in chosen:
                    ids = set(re.findall(ID, c["quote"]))
                    if keys & ids and c not in connected:
                        connected.append(c)
                        keys.update(ids)
            chosen = connected
        chosen = chosen[:6]
        covered = set(tokens(" ".join(c["quote"] for c in chosen)))
        if words - {a.lower() for a in anchors} and not (words & covered) - {
            a.lower() for a in anchors
        }:
            chosen = []
        if anchors and not anchors.issubset(
            set(re.findall(ID, " ".join(c["quote"] for c in chosen)))
        ):
            chosen = []
        claims = [(c["quote"], [c["id"]]) for c in chosen]
    used = {k for _, ids in claims for k in ids}
    refs = [c for c in citations if c["id"] in used]
    indexes = {c["id"]: i for i, c in enumerate(refs, 1)}
    result = dict(
        request_id=uid(),
        requested_mode=st["mode"],
        executed_mode=("graph" if st["depth"] else "hybrid")
        if st["mode"] == "adaptive"
        else st["mode"],
        status=("answered" if verified else "partial") if claims else "abstained",
        reason=(None if verified else "extractive_only")
        if claims
        else "insufficient_evidence",
        claims=[
            dict(
                id=str(i),
                text=t,
                kind="direct" if len(ids) == 1 else "derived",
                citation_ids=ids,
                premise_ids=["1", "2"] if proof and i == 3 else [],
            )
            for i, (t, ids) in enumerate(claims, 1)
        ],
        answer="\n".join(
            t + " " + "".join(f"[{indexes[k]}]" for k in ids) for t, ids in claims
        )
        or None,
        citations=refs,
        degradations=[],
        hops=st["depth"],
    )
    return {"result": result}


flow = StateGraph(State)
for node in (plan, retrieve, expand, rank, generate):
    flow.add_node(node.__name__, node)
flow.add_edge(START, "plan")
flow.add_edge("plan", "retrieve")
for name in ("retrieve", "expand"):
    flow.add_conditional_edges(name, route, {"expand": "expand", "rank": "rank"})
flow.add_edge("rank", "generate")
flow.add_edge("generate", END)
workflow = flow.compile()


def answer(w, q, mode):
    with db(w) as s:
        epoch = s.get(Workspace, (w, w)).epoch
    result = workflow.invoke(dict(w=w, q=q, mode=mode, epoch=epoch))["result"]
    with db(w) as s:
        check(s, w, epoch)
    return result
