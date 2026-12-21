"""Compare deployed retrieval paths with isolated native storage and frozen evidence."""

import json, os, sys, time, random, platform
from collections import Counter
from pathlib import Path
from .fixtures import DIR, verify

MODES = ["vector", "hybrid", "adaptive"]


def dataset(name):
    prefix = "hotpot50/" if name == "hotpot50" else "test-"
    docs, cases = (
        [
            json.loads(x)
            for x in (DIR / (prefix + k + ".jsonl")).read_bytes().splitlines()
        ]
        for k in ("documents", "questions")
    )
    if name == "controlled":
        verify(docs, cases)
        cases = [c for c in cases if c["hops"] > 1 or c["label"] != "answerable"]
    elif name == "hotpot50":
        from .hotpot import contains

        by = {d["chunk_id"]: d for d in docs}
        if len({r["id"] for r in cases}) != 50:
            raise ValueError("Expected 50 distinct questions")
        for r in cases:
            a, b = [by[i] for i in r["expected_chunk_ids"]]
            if not (
                contains(a["text"], b["title"])
                and contains(b["text"], r["reference"])
                and all(
                    any(q in d["text"] for d in [a, b]) for q in r["reference_evidence"]
                )
            ):
                raise ValueError("Broken support")
    else:
        raise ValueError(name)
    return docs, cases


def score(case, r, texts):
    gold = set(case["expected_chunk_ids"])
    ranked = [x["chunk_id"] for x in r["retrieval"]]
    refs = {x["id"]: x for x in r["citations"]}
    cited = {x["chunk_id"] for x in refs.values()}
    expected = case["label"] == "answerable"
    abstain = r["status"] == "abstained"
    claims = r["claims"]

    def supported(c):
        spans = [refs[k] for k in c["citation_ids"]]
        if not spans or not all(
            texts[x["chunk_id"]][x["start_cp"] : x["end_cp"]] == x["quote"]
            for x in spans
        ):
            return False
        if c["kind"] == "direct":
            return c["text"] == spans[0]["quote"]
        for path in r["evidence_paths"]:
            if [x["quote"] for x in spans] != [e["quote"] for e in path]:
                continue
            pairs = [
                (e["subject"], e["object"])
                if e["direction"] == 1
                else (e["object"], e["subject"])
                for e in path
            ]
            if pairs[-1][1] == c["text"] and all(
                a[1] == b[0] for a, b in zip(pairs, pairs[1:])
            ):
                return True
        return False

    ratio = lambda n, d: n / d if d else None
    return dict(
        status=r["status"],
        response=r["answer"],
        ranked=ranked,
        cited=sorted(cited),
        claims=[
            dict(
                text=c["text"], sources=[refs[k]["chunk_id"] for k in c["citation_ids"]]
            )
            for c in claims
        ],
        graph_hits=sum("graph" in x["channels"] for x in r["retrieval"]),
        correct=(
            r["status"] == "answered"
            and bool(claims)
            and claims[-1]["text"].casefold().strip()
            == case["reference"].casefold().strip()
        )
        if expected
        else abstain,
        citation_precision=ratio(len(cited & gold), len(cited)),
        citation_recall=ratio(len(cited & gold), len(gold)) if expected else None,
        context_precision=ratio(len(set(ranked) & gold), 10) if gold else None,
        context_recall=ratio(len(set(ranked) & gold), len(gold)),
        faithfulness=ratio(sum(supported(c) for c in claims), len(claims)),
        tokens=0 if not r["model_calls"] else None,
        cost=None,
    )


def run(name, target):
    from graphmind.db import (
        db,
        init,
        Document,
        Chunk,
        Posting,
        uid,
        digest,
        pg,
        workspaces,
    )
    from graphmind.models import PROFILE, embed, extract, tokens, EMBED, RANK, reranker
    from graphmind.resolution import mentions
    from graphmind.index import project, read_graph, vectors, scope, collection
    from graphmind.reason import answer

    if (
        not pg
        or not os.getenv("NEO4J_URI")
        or not os.getenv("QDRANT_URL", "").startswith("http")
    ):
        raise RuntimeError("Native services required")
    if len(workspaces()) != 1 or any(
        os.getenv(role + "_MODEL") for role in ["GENERATE", "VERIFY", "PLAN", "EXTRACT"]
    ):
        raise RuntimeError("Use one new disposable workspace without chat roles")
    w = workspaces()[0]
    docs, cases = dataset(name)
    init()
    with db(w) as s:
        from sqlalchemy import select

        if s.scalar(select(Document.id).where(Document.w == w)):
            raise RuntimeError("Use an empty workspace")
    target.mkdir(parents=True, exist_ok=False)
    random.Random(42).shuffle(docs)
    texts = {d["chunk_id"]: d["text"] for d in docs}
    # Qdrant IDs are collection-global, so generate fresh keys and map back for scoring.
    ids = {k: uid() for k in texts}
    original = {v: k for k, v in ids.items()}
    with db(w) as s:
        for i in range(0, len(docs), 32):
            batch = docs[i : i + 32]
            chunks = []
            for d, v in zip(batch, embed([d["text"] for d in batch]), strict=True):
                body = d["text"]
                counts = Counter(tokens(body))
                doc = Document(
                    w=w,
                    id=uid(),
                    name=d["document_id"],
                    original=body.encode(),
                    checksum=digest(body),
                    profile=PROFILE,
                    revision=uid(),
                    active=uid(),
                )
                s.add(doc)
                s.flush()
                c = Chunk(
                    w=w,
                    id=ids[d["chunk_id"]],
                    doc=doc.id,
                    revision=doc.revision,
                    build=doc.active,
                    start=0,
                    body=body,
                    length=sum(counts.values()),
                    vector=v,
                    facts=extract(body),
                )
                s.add(c)
                s.flush()
                s.add_all(mentions(c))
                chunks.append(c)
                s.add_all(
                    Posting(w=w, term=k, freq=f, chunk=c.id) for k, f in counts.items()
                )
            project(w, chunks)
            print("indexed", i + len(batch), flush=True)
    rows = read_graph(
        w,
        "MATCH (c:Chunk {w:$w}) OPTIONAL MATCH (a:Assertion {w:$w})-[:SUPPORTED_BY]->(c) RETURN c.id AS id,collect([a.subject,a.p,a.object]) AS facts",
    )
    if len(rows) != len(docs) or vectors().count(
        collection, count_filter=scope(w=w), exact=True
    ).count != len(docs):
        raise RuntimeError("Projection mismatch")
    facts = {original[r["id"]]: r["facts"] for r in rows}
    for d in docs:
        if any(f[:3] not in facts[d["chunk_id"]] for f in extract(d["text"])):
            raise RuntimeError("Missing relationship")
    reranker().predict([("warm up", "model initialization")])
    meta = dict(
        dataset=name,
        questions=len(cases),
        documents=len(docs),
        hash=digest(json.dumps([docs, cases])),
        modes=MODES,
        embedding=EMBED,
        reranker=RANK,
        profile=PROFILE,
        generator="structured or excerpt",
        top_k=10,
        python=platform.python_version(),
        threads=os.getenv("OMP_NUM_THREADS"),
        seed=42,
        graph="Neo4j",
        vector="Qdrant",
        sql="PostgreSQL",
        assertions=sum(len(extract(d["text"])) for d in docs),
    )
    (target / "config.json").write_text(json.dumps(meta, indent=2) + "\n")
    with (target / "raw.jsonl").open("x", encoding="utf8") as out:
        for n, case in enumerate(cases):
            for mode in MODES[n % 3 :] + MODES[: n % 3]:
                row = dict(
                    case=case["id"], mode=mode, answerable=case["label"] == "answerable"
                )
                start = time.perf_counter()
                try:
                    r = answer(w, case["question"], mode)
                    row["seconds"] = time.perf_counter() - start
                    for hit in r["retrieval"] + r["citations"]:
                        hit["chunk_id"] = original[hit["chunk_id"]]
                    row.update(score(case, r, texts))
                except Exception as e:
                    row.update(
                        seconds=time.perf_counter() - start,
                        error=type(e).__name__,
                        correct=False,
                    )
                print(json.dumps(row), file=out, flush=True)
            if n % 5 == 0:
                print(n + 1, flush=True)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
