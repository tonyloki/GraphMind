"""Construct labels from authored fact tables, then independently check against rendered files in SQL."""

import json, sqlite3, uuid
from pathlib import Path

DIR = Path(__file__).parent


def key(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "graphmind:v1/" + name))


def build(split, n):
    docs = []
    cases = []
    verbs = [
        "funds",
        "licenses",
        "operates",
        "owns",
        "acquired",
        "employs",
        "sponsors",
        "audits",
    ]

    def statement(a, p, b, year):
        text = f"{a} {p} {b} in {year}."
        record = dict(document_id=key(text), chunk_id=key("chunk/" + text), text=text)
        docs.append(record)
        return record

    def label(question, entities, relations, documents, year, status="answerable"):
        cases.append(
            dict(
                id=split + "-" + str(len(cases) + 1),
                question=question,
                reference=entities[-1] if status == "answerable" else "",
                reference_evidence=[d["text"] for d in documents],
                expected_document_ids=[d["document_id"] for d in documents],
                expected_chunk_ids=[d["chunk_id"] for d in documents],
                expected_path=relations,
                expected_entities=entities,
                hops=len(relations),
                label=status,
                year=year,
            )
        )

    for i in range(n):
        number = i + (100 if split == "test" else 900)
        a, b, c, d = [
            f"{prefix}-{number + offset}"
            for prefix, offset in zip(
                ["LAB", "UNIT", "FIRM", "TEAM"], [0, 83, 105, 611]
            )
        ]
        year = 2020 + i % 10
        x, y, z = [verbs[(i + j) % len(verbs)] for j in [0, 3, 5]]
        first = statement(a, x, b, year)
        second = statement(b, y, c, year)
        third = statement(c, z, d, year)
        if i < 30:
            label(f"In {year}, which entity {x} {b}?", [b, a], [x], [first], year)
        label(
            f"Which entity {x} the organization that {y} {c} in {year}?",
            [c, b, a],
            [y, x],
            [second, first],
            year,
        )
        if i < 20:
            label(
                f"In {year}, who {y} the company that {z} {d}?",
                [d, c, b],
                [z, y],
                [third, second],
                year,
            )
        label(
            f"Which entity {x} the organization that {y} the company that {z} {d} in {year}?",
            [d, c, b, a],
            [z, y, x],
            [third, second, first],
            year,
        )
        if i < 10:
            label(
                f"Which entity {x} {b} in {year + 12}?",
                [b],
                [x],
                [],
                year + 12,
                "unanswerable",
            )
            item = f"ITEM-{number}"
            facts = [
                statement(f"ORG-{number + j}", "owns", item, year) for j in [0, 200]
            ]
            label(
                f"Who owns {item} in {year}?", [item], ["owns"], facts, year, "conflict"
            )
    verify(docs, cases)
    for name, data in [("documents", docs), ("questions", cases)]:
        (DIR / f"{split}-{name}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in data), encoding="utf8"
        )
    return cases


def verify(docs, cases):
    con = sqlite3.connect(":memory:")
    con.execute("create table facts(a,p,b,yr,d,c,quote)")
    for d in docs:
        a, p, b, _, yr = d["text"].rstrip(".").split()
        con.execute(
            "insert into facts values (?,?,?,?,?,?,?)",
            (a, p, b, int(yr), d["document_id"], d["chunk_id"], d["text"]),
        )
    for case in cases:
        import re

        q = case["question"]
        node = re.findall(r"[A-Z]+-[0-9]+", q)[0]
        year = int(re.search(r"\b20\d\d\b", q)[0])
        predicates = [
            p for (p,) in con.execute("select distinct p from facts") if p in q.split()
        ]
        predicates.sort(key=q.index, reverse=True)
        assert predicates == case["expected_path"]
        evidence = []
        for p in predicates:
            rows = con.execute(
                "select a,d,c,quote from facts where p=? and b=? and yr=?",
                (p, node, year),
            ).fetchall()
            evidence += rows
            if len(rows) != 1:
                break
            node = rows[0][0]
        status = (
            "unanswerable"
            if not rows
            else "conflict"
            if len(rows) > 1
            else "answerable"
        )
        assert (
            status == case["label"]
            and (node if status == "answerable" else "") == case["reference"]
        )
        for i, k in enumerate(
            ["expected_document_ids", "expected_chunk_ids", "reference_evidence"], 1
        ):
            assert sorted(x[i] for x in evidence) == sorted(case[k])
    con.close()


if __name__ == "__main__":
    build("dev", 3)
    assert len(build("test", 40)) == 150
