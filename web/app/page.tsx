"use client";
import { useState } from "react";

type Doc = { document_id: string; display_name: string; generation: number };
type Citation = {
  document_id: string;
  revision_id: string;
  chunk_id: string;
  page: number | null;
  quote: string;
  start_cp: number;
  end_cp: number;
};
import { Inspection, Evaluation, type Trace } from "./inspection";
type Result = Trace & {
  status: string;
  reason: string;
  answer: string | null;
  citations: Citation[];
  hops: number;
  executed_mode: string;
};

export default function Home() {
  const [workspace, setWorkspace] = useState(""),
    [token, setToken] = useState("");
  const [docs, setDocs] = useState<Doc[]>([]),
    [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState(""),
    [error, setError] = useState("");
  const [question, setQuestion] = useState(""),
    [mode, setMode] = useState("adaptive");
  const [result, setResult] = useState<Result>(),
    [source, setSource] = useState<Citation>();
  const [me, setMe] = useState<{ actor: string; role: string }>();
  const [members, setMembers] = useState<{ actor: string; role: string }[]>([]);
  const base = "/v1/workspaces/" + encodeURIComponent(workspace.trim());
  async function api(
    path: string,
    method = "GET",
    body?: BodyInit,
    generation?: number,
  ) {
    const headers: Record<string, string> = {
      Authorization: "Bearer " + token.trim(),
    };
    if (method !== "GET") headers["Idempotency-Key"] = crypto.randomUUID();
    if (generation) headers["If-Match"] = '"' + generation + '"';
    if (typeof body === "string") headers["Content-Type"] = "application/json";
    const r = await fetch(base + path, {
      method,
      headers,
      body,
      cache: "no-store",
    });
    if (!r.ok)
      throw Error(
        (await r.json().catch(() => null))?.error?.code ||
          "Request failed " + r.status,
      );
    return r.json();
  }
  async function task(label: string, fn: () => Promise<void>) {
    if (busy) return;
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy("");
    }
  }
  async function refresh() {
    const identity = await api("/membership");
    setMe(identity);
    setMembers(identity.role === "admin" ? await api("/members") : []);
    let next = "",
      items: Doc[] = [];
    do {
      const page = await api(
        "/documents?limit=100" + (next ? "&cursor=" + next : ""),
      );
      items = items.concat(page.items);
      next = page.next_cursor;
    } while (next);
    setDocs(items);
    setConnected(true);
  }
  async function mutate(
    path: string,
    method: string,
    body?: FormData,
    generation?: number,
  ) {
    setResult(undefined);
    setSource(undefined);
    let job = await api(path, method, body, generation);
    if (method === "DELETE") await refresh();
    for (let i = 0; i < 600; i++) {
      setBusy(job.kind + " · " + job.stage);
      if (job.state === "succeeded") {
        await refresh();
        return;
      }
      if (["failed", "superseded"].includes(job.state))
        throw Error(job.error_code || job.state);
      await new Promise((resolve) => setTimeout(resolve, 1500));
      job = await api("/jobs/" + job.job_id);
    }
    throw Error("Job still pending. Refresh the library later.");
  }
  return (
    <main>
      <header>
        <strong>
          <i>✣</i> GraphMind
        </strong>
        <small>RESEARCH WORKSPACE</small>
        {connected && (
          <button disabled={!!busy} onClick={() => location.reload()}>
            Disconnect
          </button>
        )}
      </header>
      {!connected ? (
        <form
          className="login"
          onSubmit={(e) => {
            e.preventDefault();
            task("Connecting", refresh);
          }}
        >
          <small>PRIVATE LIBRARY</small>
          <h1>Open a workspace</h1>
          <label>
            Workspace ID
            <input
              required
              value={workspace}
              onChange={(e) => setWorkspace(e.target.value)}
            />
          </label>
          <label>
            Access token
            <input
              required
              type="password"
              autoComplete="off"
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
          </label>
          <button className="accent" disabled={!!busy}>
            Connect →
          </button>
        </form>
      ) : (
        <div className="grid">
          <aside>
            <small>LIBRARY · {docs.length}</small>
            <details>
              <summary>
                {me?.actor} / {me?.role}
              </summary>
              {workspace}
              {members.map((m) => (
                <div key={m.actor}>
                  {m.actor} / {m.role}
                  {me?.actor !== m.actor && (
                    <button
                      disabled={!!busy}
                      onClick={() =>
                        confirm("Revoke " + m.actor + "?") &&
                        task("Revoking", async () => {
                          await api(
                            "/members/" + encodeURIComponent(m.actor),
                            "DELETE",
                          );
                          await refresh();
                        })
                      }
                    >
                      Revoke
                    </button>
                  )}
                </div>
              ))}
            </details>
            {me?.role !== "reader" && (
              <label className="upload">
                ＋ Add documents
                <input
                  disabled={!!busy}
                  type="file"
                  multiple
                  accept=".txt,.pdf,.docx,.csv"
                  onChange={(e) => {
                    const files = Array.from(e.target.files || []);
                    e.target.value = "";
                    task("Uploading", async () => {
                      for (const f of files) {
                        const data = new FormData();
                        data.set("file", f);
                        await mutate("/documents", "POST", data);
                      }
                    });
                  }}
                />
              </label>
            )}
            {docs.map((d) => (
              <article key={d.document_id}>
                <b>{d.display_name}</b>
                {me?.role !== "reader" && (
                  <div>
                    <label>
                      Replace
                      <input
                        type="file"
                        disabled={!!busy}
                        accept=".pdf,.txt,.docx,.csv"
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          e.target.value = "";
                          if (!f || !confirm("Replace " + d.display_name + "?"))
                            return;
                          const data = new FormData();
                          data.set("file", f);
                          task("Replacing", () =>
                            mutate(
                              "/documents/" + d.document_id + "/content",
                              "PUT",
                              data,
                              d.generation,
                            ),
                          );
                        }}
                      />
                    </label>
                    <button
                      disabled={!!busy}
                      onClick={() =>
                        task("Reindexing", () =>
                          mutate(
                            "/documents/" + d.document_id + "/reindex",
                            "POST",
                            undefined,
                            d.generation,
                          ),
                        )
                      }
                    >
                      Re-index
                    </button>
                    {me?.role === "admin" && (
                      <button
                        disabled={!!busy}
                        onClick={() =>
                          confirm("Delete " + d.display_name + "?") &&
                          task("Deleting", () =>
                            mutate(
                              "/documents/" + d.document_id,
                              "DELETE",
                              undefined,
                              d.generation,
                            ),
                          )
                        }
                      >
                        Delete
                      </button>
                    )}
                  </div>
                )}
              </article>
            ))}
            <button
              disabled={!!busy}
              onClick={() => task("Refreshing", refresh)}
            >
              ↻ Refresh
            </button>
          </aside>
          <section>
            <small>ASK YOUR DOCUMENTS</small>
            <h1>Trace the evidence</h1>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                task("Finding evidence", async () => {
                  setSource(undefined);
                  setResult(undefined);
                  setResult(
                    await api(
                      "/answers",
                      "POST",
                      JSON.stringify({ question, mode }),
                    ),
                  );
                });
              }}
            >
              <textarea
                aria-label="Question"
                required
                maxLength={8000}
                placeholder="Ask a question across your sources…"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
              <footer>
                <select
                  aria-label="Retrieval mode"
                  value={mode}
                  onChange={(e) => setMode(e.target.value)}
                >
                  {["adaptive", "graph", "hybrid", "vector"].map((m) => (
                    <option key={m}>{m}</option>
                  ))}
                </select>
                <button
                  className="accent"
                  disabled={!!busy || !question.trim()}
                >
                  Ask ↗
                </button>
              </footer>
            </form>
            <Evaluation />
            {result && (
              <div className="answer">
                <small>
                  {result.status} · {result.executed_mode} · {result.hops}{" "}
                  expansion rounds
                </small>
                <p>
                  {result.answer ||
                    "Insufficient evidence in the active documents."}
                </p>
                {result.reason === "extractive_only" && (
                  <em>Source excerpts only. No generated conclusion.</em>
                )}
                <Inspection
                  trace={result}
                  names={
                    new Map(docs.map((d) => [d.document_id, d.display_name]))
                  }
                />
                {result.citations.map((c, i) => (
                  <article key={i}>
                    <button
                      disabled={!!busy}
                      onClick={() =>
                        task("Opening source", async () =>
                          setSource(
                            await api(
                              "/documents/" +
                                c.document_id +
                                "/revisions/" +
                                c.revision_id +
                                "/chunks/" +
                                c.chunk_id,
                            ),
                          ),
                        )
                      }
                    >
                      [{i + 1}]{" "}
                      {docs.find((d) => d.document_id === c.document_id)
                        ?.display_name || "Source"}{" "}
                      {c.page ? "· p. " + c.page : ""} ↗
                    </button>
                    <p>{c.quote}</p>
                    {source?.chunk_id === c.chunk_id && (
                      <blockquote>{source?.quote}</blockquote>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
      <div role="status">{busy || error}</div>
    </main>
  );
}
