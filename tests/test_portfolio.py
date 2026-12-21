import json
import socket
from pathlib import Path
import pytest
from configure import configure
from manage import port


def test_private_config(tmp_path):
    target = tmp_path / ".env"
    assert configure(target)
    first = target.read_bytes()
    assert not configure(target) and target.read_bytes() == first
    values = dict(line.split("=", 1) for line in first.decode().splitlines())
    assert len(set(values.values())) == 5
    assert all(len(v) == 64 for k, v in values.items() if k != "WORKSPACES")


def test_bound_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        with pytest.raises(SystemExit, match="unavailable"):
            port(s.getsockname()[1])


def test_natural_support_and_controls():
    from benchmarks.native import dataset

    docs, questions = dataset("hotpot50")
    assert len(docs) == 500 and len(questions) == 50
    assert all(len(q["expected_chunk_ids"]) == 2 for q in questions)
    _, controlled = dataset("controlled")
    assert sum(c["label"] == "answerable" for c in controlled) == 100
    assert len(controlled) == 120


def test_score_rejects_excerpt_and_missing_span():
    from benchmarks.native import score

    case = dict(expected_chunk_ids=["source"], reference="Paris", label="answerable")
    result = dict(
        status="partial",
        answer="Paris",
        retrieval=[dict(chunk_id="source", channels=["dense"])],
        claims=[dict(text="Paris", citation_ids=["c"], kind="direct")],
        citations=[
            dict(id="c", chunk_id="source", start_cp=0, end_cp=5, quote="Paris")
        ],
        model_calls=[],
    )
    row = score(case, result, {"source": "wrong"})
    assert not row["correct"] and row["faithfulness"] == 0
    assert row["context_precision"] == 0.1 and row["context_recall"] == 1


def test_native_report_supports_hybrid():
    from graphmind.api import Benchmark
    from benchmarks.report import summarize
    from benchmarks.native import MODES

    row = dict(
        case="example", correct=False, answerable=True, status="partial", seconds=1
    )
    stats = summarize([row])
    assert stats["correct_abstention"] is None and stats["accuracy"] == 0
    baseline = json.loads(Path("benchmarks/results/test/summary.json").read_bytes())
    Benchmark(**{**baseline, "strategies": {mode: stats for mode in MODES}})
