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
import { RunHistory, type Run } from "./runs";
import { Inspection, Evaluation, type Trace } from "./inspection";
type Result = Trace & {
  status: string;
  reason: string;
  answer: string | null;
  citations: Citation[];
  hops: number;
  summary: string;
  resolved_question?: string;
  verification: {
    claim_id: string | null;
    status: string;
    confidence: string;
  }[];
  evidence_paths: {
    direction: number;
    document_id: string;
    predicate: string;
    subject: string;
    object: string;
    quote: string;
  }[][];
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
  const [threads, setThreads] = useState<{ id: string; title: string }[]>([]);
  const [thread, setThread] = useState("");
  const [messages, setMessages] = useState<
    { id: string; role: string; content: string; details: Result }[]
  >([]);
  const [pairs, setPairs] = useState<
    {
      id: string;
      status: string;
      names: string[];
      sources: { quote: string }[];
      features: { score: number };
    }[]
  >([]);
  async function openThread(id: string) {
    setSource(undefined);
    setResult(undefined);
    setMessages([]);
    setThread(id);
    if (id) {
      const data = await api("/conversations/" + id);
      setMessages(data.messages);
      setResult(data.messages.at(-1)?.details);
    }
  }
  const [runs, setRuns] = useState<Run[]>([]);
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
    setRuns(await api("/runs"));
    setThreads(await api("/conversations"));
    setPairs(identity.role === "admin" ? await api("/entities") : []);
    if (thread) await openThread(thread);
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
            <small>CONVERSATIONS</small>
            <button
              disabled={!!busy}
              onClick={() => task("Starting", () => openThread(""))}
            >
              + New conversation
            </button>
            {threads.map((t) => (
              <button
                key={t.id}
                className="passage"
                aria-pressed={thread === t.id}
                disabled={!!busy}
                onClick={() => task("Opening", () => openThread(t.id))}
              >
                {t.title}
              </button>
            ))}
            {thread && (
              <div>
                {["Rename", "Reset", "Remove"].map((op) => (
                  <button
                    key={op}
                    disabled={!!busy}
                    onClick={() =>
                      task(op, async () => {
                        const url = "/conversations/" + thread;
                        if (op === "Rename") {
                          const title = prompt("Conversation title");
                          if (title)
                            await api(url, "PATCH", JSON.stringify({ title }));
                        } else if (confirm(op + " this conversation?")) {
                          await api(
                            url + (op === "Reset" ? "?reset=true" : ""),
                            "DELETE",
                          );
                          await openThread(op === "Remove" ? "" : thread);
                        }
                        setThreads(await api("/conversations"));
                      })
                    }
                  >
                    {op}
                  </button>
                ))}
              </div>
            )}
            <hr />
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
            {messages.length === 0 && (
              <p>Start with a question about your library.</p>
            )}
            {messages.map((m, i) => (
              <div key={m.id} className="turn">
                {m.role === "user" ? (
                  <strong>{m.content}</strong>
                ) : i < messages.length - 1 ? (
                  <button
                    onClick={() => {
                      setResult(m.details);
                      setSource(undefined);
                    }}
                  >
                    {m.content || "Insufficient evidence"} - Inspect
                  </button>
                ) : null}
              </div>
            ))}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                task("Finding evidence", async () => {
                  setSource(undefined);
                  setResult(undefined);
                  const id =
                    thread || (await api("/conversations", "POST", "{}")).id;
                  await api(
                    "/conversations/" + id + "/messages",
                    "POST",
                    JSON.stringify({ question, mode }),
                  );
                  setQuestion("");
                  await openThread(id);
                  setThreads(await api("/conversations"));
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
            <RunHistory
              runs={runs}
              save={
                me?.role === "admin"
                  ? (file) =>
                      task("Importing", async () => {
                        await api("/runs", "POST", await file.text());
                        setRuns(await api("/runs"));
                      })
                  : undefined
              }
            />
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
                <div className="reason-summary">{result.summary}</div>
                {result.resolved_question && (
                  <div className="resolved">
                    Question used for retrieval &middot;{" "}
                    {result.resolved_question}
                  </div>
                )}
                <div className="checks">
                  {result.verification?.map((v, i) => (
                    <span key={i} data-ok={v.status === "SUPPORTED"}>
                      {v.claim_id && "Claim " + v.claim_id + " / "}
                      {v.status
                        .replaceAll("_", " ")
                        .toLowerCase()} &middot;{" "}
                      {v.confidence.replaceAll("_", " ")}
                    </span>
                  ))}
                </div>
                {result.evidence_paths?.map((path, i) => (
                  <details className="path" key={i} open={i === 0}>
                    <summary>
                      Evidence path {i + 1} &middot; {path.length}{" "}
                      {path.length === 1 ? "link" : "links"}
                    </summary>
                    <ol>
                      {path.map((edge, j) => (
                        <li key={j}>
                          <span className="step">{j + 1}</span>
                          <b>
                            {edge.direction === 1 ? edge.subject : edge.object}
                          </b>
                          <span className="relation">
                            {edge.direction === 1 ? "" : "\u2190 "}
                            {edge.predicate}
                            {edge.direction === 1 ? " \u2192" : ""}
                          </span>
                          <b>
                            {edge.direction === 1 ? edge.object : edge.subject}
                          </b>
                          <span className="file">
                            {docs.find(
                              (d) => d.document_id === edge.document_id,
                            )?.display_name || "Source"}
                          </span>
                        </li>
                      ))}
                    </ol>
                  </details>
                ))}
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
            {me?.role === "admin" && (
              <details>
                <summary>Review identities ({pairs.length})</summary>
                {!pairs.length && <p>No pending matches.</p>}
                {pairs.map((p) => (
                  <article key={p.id}>
                    <strong>{p.names.join(" / ")}</strong>
                    <p>
                      {p.status} - review score {p.features.score}
                    </p>
                    {p.sources.map((source, i) => (
                      <blockquote key={i}>{source.quote}</blockquote>
                    ))}
                    {(p.status === "approve"
                      ? ["rollback"]
                      : p.status === "separate"
                        ? []
                        : ["approve", "reject", "advice"]
                    ).map((action) => (
                      <button
                        key={action}
                        disabled={!!busy}
                        onClick={() =>
                          task(action, async () => {
                            const value = await api(
                              "/entities/" + p.id + "/" + action,
                              "POST",
                            );
                            if (action === "advice")
                              alert(
                                value.match === null
                                  ? "No resolver configured"
                                  : value.match
                                    ? "Possible match"
                                    : "Keep separate",
                              );
                            else await refresh();
                          })
                        }
                      >
                        {action}
                      </button>
                    ))}
                  </article>
                ))}
              </details>
            )}
          </section>
        </div>
      )}
      <div role="status">{busy || error}</div>
    </main>
  );
}
