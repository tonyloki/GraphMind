"use client";
import { useState } from "react";
export type Trace = {
  retrieval: {
    chunk_id: string;
    document_id: string;
    rank: number;
    channels: string[];
    score: number | null;
  }[];
  paths: string[][];
  goals: string[];
  rewrites: string[];
  relationships: {
    subject: string;
    predicate: string;
    object: string;
    chunk_id: string;
  }[];
};
export function Inspection({
  trace,
  names,
}: {
  trace: Trace;
  names: Map<string, string>;
}) {
  const [selected, choose] = useState("");
  const evidence = trace.retrieval.find((x) => x.chunk_id === selected);
  return (
    <details>
      <summary>Inspect retrieval</summary>
      <p>Queries · {trace.goals.concat(trace.rewrites).join(" / ")}</p>
      {trace.relationships.length > 0 && (
        <>
          <h3>Extracted relationships</h3>
          <div className="edges">
            {trace.relationships.map((e, i) => (
              <button
                key={i}
                aria-pressed={selected === e.chunk_id}
                onClick={() => choose(e.chunk_id)}
              >
                <b>{e.subject}</b>
                <span>— {e.predicate} →</span>
                <b>{e.object}</b>
              </button>
            ))}
          </div>
        </>
      )}
      {evidence && (
        <p>
          Source · {names.get(evidence.document_id)} · rank {evidence.rank}
        </p>
      )}
      {trace.paths
        .filter((p) => p.length > 1)
        .map((path, i) => (
          <div key={i}>
            Path {i + 1} ·{" "}
            {path
              .map((id) => trace.retrieval.find((x) => x.chunk_id === id)?.rank)
              .join(" → ")}
          </div>
        ))}
      <h3>Ranked passages</h3>
      {trace.retrieval.map((x) => (
        <button
          key={x.chunk_id}
          className="passage"
          aria-pressed={selected === x.chunk_id}
          onClick={() => choose(x.chunk_id)}
        >
          {x.rank}. {names.get(x.document_id)} · {x.channels.join(" + ")}{" "}
          {x.score == null ? "" : " · score " + x.score.toFixed(3)}
        </button>
      ))}
    </details>
  );
}
type Metrics = {
  mode: string;
  seconds: number;
  error?: string;
  complete_support: boolean | null;
  recall: number | null;
  correct_abstention: boolean | null;
};
export function Evaluation() {
  const [cases, setCases] = useState<Metrics[]>([]);
  const [error, setError] = useState(false);
  function mean(xs: (number | boolean | null)[]) {
    const values = xs
      .filter((v) => typeof v === "boolean" || Number.isFinite(v))
      .map(Number);
    return values.length
      ? (values.reduce((a, b) => a + b, 0) / values.length).toFixed(2)
      : "—";
  }
  return (
    <details>
      <summary>Evaluation results</summary>
      <label>
        Load evaluator JSONL locally
        <input
          type="file"
          accept=".jsonl"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            try {
              if (file.size > 5000000) throw Error();
              const rows = (await file.text())
                .trim()
                .split(/\r?\n/)
                .map((l) => JSON.parse(l));
              if (
                !rows.every((r) =>
                  ["graph", "adaptive", "vector", "hybrid"].includes(r.mode),
                )
              )
                throw Error();
              setCases(rows);
              setError(false);
            } catch {
              setCases([]);
              setError(true);
            }
          }}
        />
      </label>
      {error && <p>Invalid evaluator file</p>}
      {Array.from(new Set(cases.map((x) => x.mode))).map((mode) => {
        const rows = cases.filter((r) => r.mode === mode);
        return (
          <article key={mode}>
            <strong>{mode}</strong>
            <p>
              {rows.length} cases · {rows.filter((r) => r.error).length} errors
              · mean {mean(rows.map((r) => r.seconds))} s
            </p>
            Recall@10 {mean(rows.map((r) => r.recall))} · complete support{" "}
            {mean(rows.map((r) => r.complete_support))} · correct abstention{" "}
            {mean(rows.map((r) => r.correct_abstention))}
          </article>
        );
      })}
    </details>
  );
}
