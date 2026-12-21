"""Render native comparisons from raw records. No network or model access."""

from pathlib import Path
import sys
import json, math, statistics, uuid
from .native import MODES, DIR, dataset

LABELS = ["Dense", "Hybrid", "GraphMind"]
SUITES = {
    "hotpot50": "HotpotQA bridge subset",
    "controlled": "Controlled relationships",
}
METRICS = [
    "accuracy",
    "multi_accuracy",
    "citation_precision",
    "citation_recall",
    "context_precision",
    "context_recall",
    "faithfulness",
    "correct_abstention",
    "p50",
    "p95",
    "tokens",
    "cost",
    "errors",
    "graph_queries_with_hits",
    "partial",
]


def wilson(success, n):
    p = success / n
    z = 1.96
    delta = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(p + z * z / (2 * n) + d) / (1 + z * z / n) for d in (-delta, delta)]


def summarize(rows):
    def mean(key):
        xs = [r[key] for r in rows if r.get(key) is not None]
        return statistics.mean(xs) if xs else None

    def accuracy(group):
        return sum(r["correct"] for r in group) / len(group) if group else None

    positives = [r for r in rows if r["answerable"]]
    times = sorted(r["seconds"] for r in rows)
    return dict(
        accuracy=accuracy(rows),
        multi_accuracy=accuracy(positives),
        correct_abstention=accuracy([r for r in rows if not r["answerable"]]),
        **{k: mean(k) for k in METRICS[2:7]},
        p50=statistics.median(times),
        p95=times[math.ceil(0.95 * len(times)) - 1],
        tokens=sum(r["tokens"] for r in rows)
        if all(r.get("tokens") is not None for r in rows)
        else None,
        cost=None,
        errors=sum("error" in r for r in rows),
        partial=sum(r.get("status") == "partial" for r in rows),
        graph_queries_with_hits=sum(bool(r.get("graph_hits")) for r in rows),
        wilson95=wilson(sum(r["correct"] for r in rows), len(rows)),
        failed=[r["case"] for r in rows if not r["correct"]],
        citation_failures=[
            r["case"] for r in positives if r.get("citation_recall") != 1
        ],
    )


def process(name, base=None):
    root = (
        DIR / "results" / ("native-" + name)
        if base is None
        else base / ("replay-" + name)
    )
    config = json.loads((root / "config.json").read_bytes())
    rows = list(map(json.loads, (root / "raw.jsonl").read_bytes().splitlines()))
    docs, cases = dataset(name)
    import hashlib, random

    random.Random(42).shuffle(docs)
    if hashlib.sha256(json.dumps([docs, cases]).encode()).hexdigest() != config["hash"]:
        raise ValueError("Corpus changed")
    if len(rows) != 3 * len(cases) or {(r["case"], r["mode"]) for r in rows} != {
        (c["id"], m) for c in cases for m in MODES
    }:
        raise ValueError("Missing or duplicate rows")
    stats = {mode: summarize([r for r in rows if r["mode"] == mode]) for mode in MODES}
    record = dict(
        id=str(uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(rows))),
        dataset=name,
        version=config["hash"],
        size=len(cases),
        embedding=config["embedding"],
        reranker=config["reranker"],
        generator=config["generator"],
        strategies=stats,
    )
    (root / "summary.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf8"
    )
    return stats


def render(base=None):
    all_stats = {name: process(name, base) for name in SUITES}
    lines = [
        "# Native retrieval comparison",
        "",
        "![Answer accuracy and context recall](comparison.svg)",
        "",
        "[Method, selection rules and limitations](../docs/evaluation.md). Rates range from zero to one. Latencies are seconds. N/A denotes unavailable or inapplicable values.",
        "",
    ]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 408" role="img" aria-label="Accuracy and context recall at ten by corpus and retrieval mode"><rect width="880" height="408" fill="#f5f7f4" rx="16"/><g font-family="Arial,sans-serif" fill="#173e36" font-size="15">'
    ]

    def fmt(v):
        if v is None:
            return "N/A"
        return str(round(v, 4))

    for i, (name, title) in enumerate(SUITES.items()):
        records = list(all_stats[name].values())
        lines.extend(
            [
                "## " + title,
                "",
                f"[Raw records](../benchmarks/results/native-{name}/raw.jsonl) / [Configuration](../benchmarks/results/native-{name}/config.json) / [Dashboard import](../benchmarks/results/native-{name}/summary.json)",
                "",
                "| Metric | Dense | Hybrid | GraphMind |",
                "|---|---:|---:|---:|",
            ]
        )
        for key in METRICS:
            lines.append(
                "| "
                + key.replace("_", " ")
                + " | "
                + " | ".join(fmt(s[key]) for s in records)
                + " |"
            )
        lines.extend(
            [
                "| 95% Wilson, accuracy | "
                + " | ".join(" to ".join(map(fmt, s["wilson95"])) for s in records)
                + " |",
                "",
            ]
        )
        y = 36 + 194 * i
        svg.append(
            f'<text x="24" y="{y}" font-size="19" font-weight="bold">{title}</text>'
        )
        for j, (key, label) in enumerate(
            [("accuracy", "Answer accuracy"), ("context_recall", "Context recall @ 10")]
        ):
            x = 200 + 335 * j
            svg.append(f'<text x="{x}" y="{y}">{label}</text>')
            for k, r in enumerate(records):
                h = y + 38 + 40 * k
                if not j:
                    svg.append(f'<text x="24" y="{h}">{LABELS[k]}</text>')
                v = r[key]
                color = ["#73928b", "#43837e", "#0a5946"][k]
                svg.append(
                    f'<rect x="{x}" y="{h - 14}" width="230" height="16" fill="#dce7e2"/><rect x="{x}" y="{h - 14}" width="{230 * v:.2f}" height="16" fill="{color}"/><text x="{x + 243}" y="{h}">{v:.1%}</text>'
                )
    if base is None:
        readme = DIR.parent / "README.md"
        body = readme.read_text(encoding="utf8")
        before, sep, rest = body.partition("<!-- results -->")
        _, end, after = rest.partition("<!-- /results -->")
        if not sep or not end:
            raise ValueError("Missing README benchmark boundaries")
        table = ["| Metric | Dense | Hybrid | GraphMind |", "|---|---:|---:|---:|"]
        for suite, metric, label in [
            ("hotpot50", "context_recall", "HotpotQA context recall @ 10"),
            ("hotpot50", "accuracy", "HotpotQA answer accuracy"),
            ("controlled", "multi_accuracy", "Controlled multi-hop accuracy"),
            ("controlled", "correct_abstention", "Controlled correct abstention"),
        ]:
            values = [f"{r[metric]:.1%}" for r in all_stats[suite].values()]
            table.append("| " + label + " | " + " | ".join(values) + " |")
        readme.write_text(
            before + sep + "\n" + "\n".join(table) + "\n" + end + after, encoding="utf8"
        )
    root = DIR.parent / "reports" if base is None else base
    if base is not None:
        lines = [
            line.replace("../benchmarks/results/native-", "replay-").replace(
                "[Method, selection rules and limitations](../docs/evaluation.md). ", ""
            )
            for line in lines
        ]
    root.mkdir(exist_ok=True)
    (root / "comparison.svg").write_text(
        "\n".join(svg + ["</g></svg>"]) + "\n", encoding="utf8"
    )
    (root / "benchmark-comparison.md").write_text("\n".join(lines), encoding="utf8")


if __name__ == "__main__":
    render(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
