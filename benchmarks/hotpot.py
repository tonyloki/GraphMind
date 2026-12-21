"""Freeze a deterministic, extractive subset of HotpotQA distractor validation."""

import json, re, sys, urllib.request
from pathlib import Path
from .fixtures import key

URL = "https://datasets-server.huggingface.co/rows?dataset=hotpotqa%2Fhotpot_qa&config=distractor&split=validation&offset={}&length=100"


def contains(text, phrase):
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.I) is not None


def select(rows):
    corpus = {}
    cases = []
    for r in rows:
        if r["type"] != "bridge" or r["answer"].lower() in {"yes", "no"}:
            continue
        ctx = r["context"]
        articles = dict(zip(ctx["title"], ctx["sentences"], strict=True))
        support = r["supporting_facts"]
        titles = list(dict.fromkeys(support["title"]))
        if len(titles) != 2 or len(articles) != 10:
            continue
        refs = list(zip(support["title"], support["sent_id"], strict=True))
        if any(t not in articles or not 0 <= n < len(articles[t]) for t, n in refs):
            continue
        quotes = [articles[t][n].strip() for t, n in refs]
        if not all(quotes):
            continue
        # The first supporting article explicitly names the second, which states the answer.
        links = [
            (x, y)
            for x, y in (titles, titles[::-1])
            if any(t == x and contains(s, y) for (t, _), s in zip(refs, quotes))
            and any(
                t == y and contains(s, r["answer"]) for (t, _), s in zip(refs, quotes)
            )
        ]
        if len(links) != 1:
            continue
        x, y = links[0]
        docs = {t: t + "\n" + "".join(parts).strip() for t, parts in articles.items()}
        if not all(s in docs[t][:800] for (t, _), s in zip(refs, quotes)):
            continue
        ids = {}
        for t, body in docs.items():
            body = body[:800]
            k = key("hot/" + body)
            ids[t] = k
            corpus[k] = dict(
                document_id=key("article/" + body), chunk_id=k, title=t, text=body
            )
        cases.append(
            dict(
                id=r["id"],
                question=r["question"],
                reference=r["answer"],
                label="answerable",
                hops=2,
                bridge=[x, y],
                expected_chunk_ids=[ids[x], ids[y]],
                reference_evidence=quotes,
                supporting_facts=support,
            )
        )
        if len(cases) == 50:
            break
    if len(cases) != 50:
        raise ValueError(f"Only {len(cases)} eligible questions")
    return sorted(corpus.values(), key=lambda d: d["chunk_id"]), cases


def freeze(folder):
    rows = []
    for offset in range(0, 400, 100):
        cache = Path(".cache") / ("hot" + (str(offset) if offset else "") + ".json")
        cache.parent.mkdir(exist_ok=True)
        if not cache.exists():
            cache.write_bytes(
                urllib.request.urlopen(URL.format(offset), timeout=60).read()
            )
        rows.extend(x["row"] for x in json.loads(cache.read_bytes())["rows"])
    docs, cases = select(rows)
    folder.mkdir(parents=True, exist_ok=True)
    for name, items in [("documents", docs), ("questions", cases)]:
        with (folder / (name + ".jsonl")).open("x", encoding="utf8") as f:
            for r in items:
                print(json.dumps(r, ensure_ascii=False), file=f)
    print(len(docs), len(cases))


if __name__ == "__main__":
    freeze(Path(sys.argv[1]))
