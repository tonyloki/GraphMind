"""Run all modes against identical real local indexes in a disposable workspace."""

import sys, os, tempfile, uuid, time, json, math, statistics
from collections import Counter
from pathlib import Path
from .fixtures import DIR, verify

MODES = ("vector", "fusion", "graph_raw", "graph", "adaptive")


def measure(case, result):
    gold = set(case["expected_chunk_ids"])
    ids = [x["chunk_id"] for x in result["retrieval"]]
    cited = {x["chunk_id"] for x in result["citations"]}
    abstain = result["status"] == "abstained"
    expected = case["label"] == "answerable"
    scores = {"abstained": abstain, "answerable": expected, "hops": case["hops"]}
    for k in (5, 10):
        hits = len(gold.intersection(ids[:k]))
        scores["recall" + str(k)] = hits / len(gold) if gold else None
        scores["precision" + str(k)] = hits / k if gold else None

    def dcg(xs):
        return sum(1 / math.log2(i + 2) for i, x in enumerate(xs[:10]) if x in gold)

    calls = result["model_calls"]
    scores.update(
        rr=next((1 / i for i, x in enumerate(ids, 1) if x in gold), 0)
        if gold
        else None,
        ndcg10=dcg(ids) / dcg(list(gold)) if gold else None,
        citation_precision=len(gold & cited) / len(cited) if cited else None,
        citation_recall=len(gold & cited) / len(gold) if gold and expected else None,
        evidence_complete=gold <= cited if expected else None,
        path_correct=any(
            [e["chunk_id"] for e in p] == case["expected_chunk_ids"]
            and [e["predicate"] for e in p] == case["expected_path"]
            for p in result["evidence_paths"]
        )
        if expected
        else None,
        correct=(
            result["status"] == "answered"
            and case["reference"] in (result["answer"] or "")
            and gold <= cited
        )
        if expected
        else abstain,
        tokens=sum((x["input_tokens"] or 0) + (x["output_tokens"] or 0) for x in calls)
        if all(
            x["input_tokens"] is not None and x["output_tokens"] is not None
            for x in calls
        )
        else None,
        cost=sum(x["cost_usd"] for x in calls)
        if calls and all(x["cost_usd"] is not None for x in calls)
        else None,
    )
    return scores


def summarize(rows):
    summary = {}
    for mode in MODES:
        group = [r for r in rows if r["mode"] == mode]
        if not group:
            continue
        times = sorted(r["seconds"] for r in group)
        stats = {}
        for metric in [
            "precision5",
            "precision10",
            "recall5",
            "recall10",
            "rr",
            "ndcg10",
            "path_correct",
            "citation_precision",
            "citation_recall",
            "evidence_complete",
        ]:
            values = [r[metric] for r in group if r.get(metric) != None]
            stats[metric] = statistics.mean(values) if values else None
        tp = sum(not r["answerable"] and r.get("abstained", False) for r in group)
        ratio = lambda n, d: n / d if d else None
        multi = [r for r in group if r["hops"] > 1 and r["answerable"]]
        n = len(group)
        acc = sum(r.get("correct", False) for r in group) / n
        z = 1.96
        center = (acc + z * z / (2 * n)) / (1 + z * z / n)
        margin = (
            z * math.sqrt(acc * (1 - acc) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        )
        stats.update(
            n=n,
            accuracy=acc,
            wilson95=[center - margin, center + margin],
            multi_accuracy=ratio(
                sum(r.get("correct", False) for r in multi), len(multi)
            ),
            p50=statistics.median(times),
            p95=times[math.ceil(0.95 * n) - 1],
            error_rate=sum("error" in r for r in group) / n,
            abstention_precision=ratio(
                tp, sum(r.get("abstained", False) for r in group)
            ),
            abstention_recall=ratio(tp, sum(not r["answerable"] for r in group)),
            failed=[r["case"] for r in group if not r.get("correct")],
            citation_failures=[
                r["case"]
                for r in group
                if r["answerable"] and not r.get("evidence_complete")
            ],
            path_failures=[r["case"] for r in multi if not r.get("path_correct")],
            tokens=sum(r["tokens"] for r in group)
            if all(r.get("tokens") != None for r in group)
            else None,
            cost=sum(r["cost"] for r in group)
            if all(r.get("cost") != None for r in group)
            else None,
        )
        summary[mode] = stats
    return summary


def run(split, out):
    assert split in ("test", "dev")
    read = lambda name: [
        json.loads(l) for l in (DIR / f"{split}-{name}.jsonl").read_text().splitlines()
    ]
    docs, cases = read("documents"), read("questions")
    verify(docs, cases)
    out.mkdir(parents=True, exist_ok=True)
    w = str(uuid.uuid4())
    with tempfile.TemporaryDirectory() as folder:
        os.environ.update(
            WORKSPACES=w,
            DATABASE_URL="sqlite:///" + Path(folder).as_posix() + "/bench.db",
        )
        for k in (
            "QDRANT_URL",
            "NEO4J_URI",
            "PLAN_MODEL",
            "EXTRACT_MODEL",
            "VERIFY_MODEL",
            "GENERATE_MODEL",
        ):
            os.environ.pop(k, None)
        from graphmind.db import db, init, engine, Document, Chunk, Posting, uid, digest
        from graphmind.models import embed, extract, tokens, PROFILE, EMBED, RANK
        from graphmind.reason import answer
        from graphmind.resolution import mentions

        init()
        embeddings = embed([d["text"] for d in docs])
        with db(w) as s:
            for d, v in zip(docs, embeddings, strict=True):
                body = d["text"]
                counts = Counter(tokens(body))
                doc = Document(
                    w=w,
                    id=d["document_id"],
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
                    id=d["chunk_id"],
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
                s.add_all(
                    Posting(w=w, term=k, freq=f, chunk=c.id) for k, f in counts.items()
                )
        rows = []
        texts = {d["chunk_id"]: d["text"] for d in docs}
        with (out / "raw.jsonl").open("x", encoding="utf8") as f:
            for i, case in enumerate(cases):
                for mode in MODES[i % 5 :] + MODES[: i % 5]:
                    row = dict(
                        case=case["id"],
                        mode=mode,
                        hops=case["hops"],
                        answerable=case["label"] == "answerable",
                    )
                    start = time.perf_counter()
                    try:
                        r = answer(w, case["question"], mode)
                        row.update(
                            measure(case, r),
                            response=r["answer"],
                            contexts=[texts[x["chunk_id"]] for x in r["retrieval"]],
                            citations=[c["chunk_id"] for c in r["citations"]],
                        )
                    except Exception as error:
                        row["error"] = type(error).__name__
                    row["seconds"] = time.perf_counter() - start
                    rows.append(row)
                    print(json.dumps(row), file=f, flush=True)
        engine.dispose()
        report = dict(
            id=uid(),
            dataset=split,
            version=digest(json.dumps([cases, docs])),
            size=len(cases),
            embedding=EMBED,
            reranker=RANK,
            generator="structured",
            strategies=summarize(rows),
        )
        (out / "summary.json").write_text(json.dumps(report, indent=2))
        print(len(rows), "requests", sum("error" in r for r in rows), "errors")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
