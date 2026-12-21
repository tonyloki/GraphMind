"use client";
export type Run = {
  id: string;
  dataset: string;
  version: string;
  size: number;
  embedding: string;
  reranker: string;
  generator: string;
  strategies: Record<
    string,
    Record<string, number | null | Array<string | number>>
  >;
};
export function RunHistory({
  runs,
  save,
}: {
  runs: Run[];
  save?: (f: File) => void;
}) {
  return (
    <details>
      <summary>Compare saved benchmarks ({runs.length})</summary>
      {save && (
        <label>
          Import summary.json
          <input
            type="file"
            accept=".json"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) save(f);
              e.target.value = "";
            }}
          />
        </label>
      )}
      {!runs.length && <p>No benchmark summaries in this workspace.</p>}
      {runs.map((r) => (
        <details key={r.id}>
          <summary>
            {r.dataset} / {r.size} questions / {r.id}
          </summary>
          <p>
            Dataset {r.version} · {r.embedding} · {r.reranker} · {r.generator}
          </p>
          <div style={{ overflowX: "auto" }}>
            <table>
              <caption>Retrieval comparison</caption>
              <thead>
                <tr>
                  <th>Metric</th>
                  {Object.keys(r.strategies).map((m) => (
                    <th key={m}>{m}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Array.from(
                  new Set(
                    Object.values(r.strategies).flatMap((s) => Object.keys(s)),
                  ),
                ).map((name) => (
                  <tr key={name}>
                    <th scope="row">{name}</th>
                    {Object.entries(r.strategies).map(([m, s]) => {
                      const v = s[name];
                      return (
                        <td key={m}>
                          {Array.isArray(v) ? (
                            <details>
                              <summary>{v.length} values</summary>
                              {v.join(", ")}
                            </details>
                          ) : typeof v === "number" ? (
                            Number(v.toFixed(4))
                          ) : (
                            "N/A"
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      ))}
    </details>
  );
}
