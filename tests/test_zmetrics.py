import json
from collections import Counter
from benchmarks.fixtures import DIR, verify
from benchmarks.run import summarize, measure


def test_splits():
    keys = set()
    for split in ("dev", "test"):
        docs, cases = (
            [
                json.loads(l)
                for l in (DIR / f"{split}-{n}.jsonl").read_text().splitlines()
            ]
            for n in ("documents", "questions")
        )
        verify(docs, cases)
        ids = {d["document_id"] for d in docs}
        assert not keys & ids
        keys.update(ids)
        if split == "test":
            assert len(set(c["question"] for c in cases)) == 150
            assert Counter(
                c["hops"] if c["label"] == "answerable" else 0 for c in cases
            ) == {1: 30, 2: 60, 3: 40, 0: 20}


def test_metrics():
    row = measure(
        dict(
            expected_chunk_ids=["good"],
            label="answerable",
            hops=1,
            expected_path=["owns"],
            reference="correct",
        ),
        dict(
            retrieval=[{"chunk_id": "other"}, {"chunk_id": "good"}],
            status="abstained",
            citations=[],
            model_calls=[],
            evidence_paths=[],
        ),
    )
    assert (
        row["rr"] == 0.5
        and row["recall5"] == 1
        and row["precision5"] == 0.2
        and not row["correct"]
    )
    report = summarize([dict(**row, case="case", mode="graph", seconds=0.01)])
    assert (
        report["graph"]["failed"] == ["case"]
        and report["graph"]["abstention_precision"] == 0
    )
