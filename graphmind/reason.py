import math
import re
from collections import Counter
from typing import TypedDict

import numpy as np
from langgraph.graph import END, START, StateGraph
from sqlalchemy import func, select

from .db import Chunk, Document, Posting, Workspace, active, db, digest, env, uid
from .index import collection, neighbors, scope, vectors
from . import planner, verification
from .resolution import identities, normalize
from .index import predicates
from .models import usage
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
    scores: dict
    rewrites: list
    channels: dict
    result: dict
    canonical: dict
    names: dict
    schema: list
    analysis: dict
    evidence_paths: list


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
    schema = (
        predicates(st["w"])
        if env("NEO4J_URI") and st["mode"] in ("graph", "graph_raw", "adaptive")
        else []
    )
    return {"goals": goals, "schema": schema}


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
        mentions, canonical, _ = identities(s, w)
        names = {}
        for m in mentions:
            names.setdefault(canonical[m.chunk, m.name], set()).add(m.name)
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
    keys = sorted(set(re.findall(ID, st["q"].upper())))
    if not keys:
        keys = sorted(
            {
                canonical[m.chunk, m.name]
                for m in mentions
                if any(
                    " " + normalize(a) + " " in " " + normalize(st["q"]) + " "
                    for a in [m.name, *m.aliases]
                    if normalize(a)
                )
            }
        )
    if not keys:
        keys = sorted({x for k in ranked[:3] for x in entities(data[k])})
    return dict(
        rows=data,
        canonical=canonical,
        names=names,
        ranked=ranked,
        channels={
            k: [
                ("dense" if i % 2 == 0 else "bm25")
                for i, ids in enumerate(lists)
                if k in ids
            ]
            for k in ranked
        },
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
            ids = neighbors(
                w, {v for k in keys for v in st["names"].get(k, {k})}, st["schema"]
            )
            query = active(w).where(Chunk.id.in_(ids))
        else:
            query = active(w)
        more = {c.id: c for c in s.scalars(query)}
        data = {**data, **more}
        ids = sorted(more)
    for key, path in st["frontier"]:
        if (key, tuple(path)) in seen:
            continue
        seen.add((key, tuple(path)))
        count = 0
        for k in ids:
            if k not in data or k in path:
                continue
            c = data[k]
            for a, p, b, start, end in c.facts:
                a, b = [st["canonical"].get((k, t), t) for t in (a, b)]
                if key not in (a, b):
                    continue
                chain = path + [k]
                paths.append(chain)
                other = b if key == a else a
                if other in st["names"] and (other, tuple(chain)) not in seen:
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
        frontier=frontier[:24],
        seen=sorted(seen),
    )


def route(st):
    if (
        st["mode"] in ("graph", "graph_raw", "adaptive")
        and st["frontier"]
        and st["depth"] < planner.DEPTH
        and len(st["paths"]) < 120
    ):
        return "expand"
    return "rank"


def rank(st):
    data = st["rows"]
    graph_ids = list(dict.fromkeys(k for path in st["paths"] for k in path))
    lists = [st["ranked"], graph_ids]
    rewrites = []
    grades = {}
    channels = {k: list(v) for k, v in st["channels"].items()}
    for k in graph_ids:
        channels.setdefault(k, []).append("graph")
    # Recover passages missed by extraction using evidence-bound bridge identifiers.
    if st["mode"] == "adaptive" and st["paths"]:
        terms = sorted(
            {x[0] for x in st["seen"]} - set(re.findall(ID, st["q"].upper()))
        )[:3]
        with db(st["w"]) as s:
            check(s, st["w"], st["epoch"])
            for key in terms:
                rewritten = (
                    sorted(st["names"].get(key, {key}))[0]
                    + " "
                    + " ".join(
                        t for t in tokens(st["q"]) if len(t) > 4 and "-" not in t
                    )
                )
                rewrites.append(rewritten)
                ids = bm25(s, st["w"], rewritten)
                for k in ids:
                    channels.setdefault(k, []).append("rewrite")
                data.update(
                    {
                        c.id: c
                        for c in s.scalars(active(st["w"]).where(Chunk.id.in_(ids)))
                    }
                )
                lists.append([k for k in ids if k in data])
    ids = fuse(lists)[:30]
    if ids and st["mode"] not in ("vector", "fusion", "graph_raw"):
        pairs = [(st["q"], data[k].body) for k in ids]
        scores = reranker().predict(pairs, show_progress_bar=False)
        grades = {k: float(v) for k, v in zip(ids, scores, strict=True)}
        if not np.isfinite(scores).all():
            raise ValueError
        ids = [k for _, k in sorted(zip(scores, ids, strict=True), reverse=True)]
    pool = list(dict.fromkeys(ids + graph_ids))[:120]
    analysis, chains = planner.solve(
        st["w"], st["q"], [data[k] for k in pool], st["canonical"]
    )
    if chains and st["mode"] in ("adaptive", "graph", "graph_raw"):
        ids = list(
            dict.fromkeys([e["chunk_id"] for path in chains[:2] for e in path] + ids)
        )
    return dict(
        ranked=ids[:10],
        rows=data,
        scores=grades,
        rewrites=rewrites,
        channels=channels,
        analysis=analysis,
        evidence_paths=chains,
    )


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
    proof = planner.proof(st["analysis"], st["evidence_paths"], citations)
    # A generated endpoint must agree with the independently derived chain.
    if proof and not st["analysis"].get("set_query") and env("GENERATE_MODEL"):
        if not env("VERIFY_MODEL"):
            raise RuntimeError
        direct = len(proof) == 1
        last = st["evidence_paths"][0][-1]
        expected = last["object" if last["direction"] == 1 else "subject"]
        premises = [t for t, _ in (proof if direct else proof[:-1])]
        draft = chat(
            "GENERATE",
            'Answer the question using the ordered evidence. Return only the exact endpoint name without punctuation as {"answer":"..."} or an empty string if insufficient.',
            dict(question=q, evidence=premises),
        )
        value = draft.get("answer")
        if not isinstance(value, str) or value.strip() != expected:
            proof = []
        else:
            check_result = chat(
                "VERIFY",
                'Is this answer entailed by the complete evidence chain for the question? Return {"supported":true} or {"supported":false}.',
                dict(question=q, answer=value, evidence=premises),
            )
            proof = (
                (proof if direct else proof[:-1] + [(value.strip(), proof[-1][1])])
                if check_result.get("supported") is True
                else []
            )
    verified = proof is not None or bool(env("GENERATE_MODEL"))
    if proof is not None:
        claims = proof
    elif citations and env("GENERATE_MODEL"):
        if not env("VERIFY_MODEL"):
            raise RuntimeError
        evidence = {str(i): c["quote"] for i, c in enumerate(citations, 1)}
        drafts = chat(
            "GENERATE",
            'Answer only with supported atomic statements. Return {"claims":[{"text":"...","ids":["source id"]}]}. Include all bridge evidence. Abstain via empty list.',
            dict(question=q, evidence=evidence),
        )
        claims = list(
            verification.atomic(
                drafts["claims"], {str(i): c for i, c in enumerate(citations, 1)}
            )
        )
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
    claims, verdicts = verification.release(
        st, citations, claims, proof is None and bool(env("GENERATE_MODEL"))
    )
    used = {k for _, ids in claims for k in ids}
    refs = [c for c in citations if c["id"] in used]
    indexes = {c["id"]: i for i, c in enumerate(refs, 1)}
    result = dict(
        request_id=uid(),
        verification=verdicts,
        plan=st["analysis"],
        evidence_paths=[
            [
                dict(
                    e,
                    channels=st["channels"].get(e["chunk_id"], []),
                    confidence="source_match",
                )
                for e in path
            ]
            for path in st["evidence_paths"]
            if all(e["chunk_id"] in st["ranked"] for e in path)
        ],
        summary=f"Checked {len(st['ranked'])} passages and found {len(st['evidence_paths'])} complete evidence paths.",
        requested_mode=st["mode"],
        executed_mode=("graph" if st["depth"] else "hybrid")
        if st["mode"] == "adaptive"
        else st["mode"],
        status=("answered" if verified and len(claims) == len(verdicts) else "partial")
        if claims
        else "abstained",
        reason=(None if verified else "extractive_only")
        if claims
        else "insufficient_evidence",
        claims=[
            dict(
                id=[v["claim_id"] for v in verdicts if v["status"] == "SUPPORTED"][
                    i - 1
                ],
                text=t,
                status="SUPPORTED",
                entities=sorted(set(re.findall(ID, t))),
                assertion_ids=[
                    e["assertion_id"]
                    for path in st["evidence_paths"]
                    for e in path
                    if any(
                        c["id"] in ids
                        and c["chunk_id"] == e["chunk_id"]
                        and c["start_cp"] == e["start_cp"]
                        for c in refs
                    )
                ],
                kind="direct" if len(ids) == 1 else "derived",
                citation_ids=ids,
                premise_ids=[str(n) for n in range(1, i)]
                if proof and len(ids) > 1
                else [],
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
        relationships=[
            dict(
                subject=a,
                predicate=p,
                object=b,
                chunk_id=k,
                start_cp=st["rows"][k].start + start,
                end_cp=st["rows"][k].start + end,
            )
            for k in st["ranked"]
            for a, p, b, start, end in st["rows"][k].facts
        ][:80],
        retrieval=[
            dict(
                chunk_id=k,
                document_id=st["rows"][k].doc,
                revision_id=st["rows"][k].revision,
                rank=i,
                channels=sorted(set(st["channels"].get(k, []))),
                score=st["scores"].get(k),
            )
            for i, k in enumerate(st["ranked"], 1)
        ],
        paths=[path for path in st["paths"] if all(k in st["ranked"] for k in path)],
        rewrites=st["rewrites"],
        goals=st["goals"],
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
    calls = []
    token = usage.set(calls)
    try:
        result = workflow.invoke(dict(w=w, q=q, mode=mode, epoch=epoch))["result"]
        result["model_calls"] = calls
    finally:
        usage.reset(token)
    with db(w) as s:
        check(s, w, epoch)
    return result
