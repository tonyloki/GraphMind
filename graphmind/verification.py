"""Independent source lookup, atomic claims and release decisions."""

import re
from .db import active, Chunk, db, digest, env
from .models import ID, chat, tokens, sentences
from .planner import words


def valid_span(c, row):
    if not row:
        return False
    start, end = c["start_cp"] - row.start, c["end_cp"] - row.start
    return (
        (row.doc, row.revision, row.build, row.id, row.page)
        == (c["document_id"], c["revision_id"], c["build_id"], c["chunk_id"], c["page"])
        and 0 <= start < end <= len(row.body)
        and row.body[start:end] == c["quote"]
        and digest(c["quote"]) == c["quote_digest"]
    )


def atomic(drafts, evidence):
    for d in drafts[:8]:
        text = d.get("text")
        ids = d.get("ids")
        if not isinstance(text, str) or len(text) > 2000 or not isinstance(ids, list):
            continue
        refs = [evidence[k]["id"] for k in ids if isinstance(k, str) and k in evidence]
        for sentence, _ in sentences(text):
            yield sentence, refs if len(refs) == len(ids) else []


def validate(
    text, refs, source, rows, *, path=None, generated=False, question="", conflict=False
):
    if conflict:
        return "CONTRADICTED"
    if not refs:
        return "INSUFFICIENT_EVIDENCE"
    if any(
        k not in source or not valid_span(source[k], rows.get(source[k]["chunk_id"]))
        for k in refs
    ):
        return "UNVERIFIABLE"
    quotes = [source[k]["quote"] for k in refs]
    if path:
        if len(path) != len(refs):
            return "INSUFFICIENT_EVIDENCE"
        last = None
        for e, key in zip(path, refs, strict=True):
            span = source[key]
            if (
                e["chunk_id"] != span["chunk_id"]
                or e["start_cp"] != span["start_cp"]
                or e["quote"] != span["quote"]
            ):
                return "UNVERIFIABLE"
            row = rows[e["chunk_id"]]
            assertion = [
                e["subject"],
                e["predicate"],
                e["object"],
                e["start_cp"] - row.start,
                e["end_cp"] - row.start,
            ]
            if assertion not in row.facts:
                return "UNVERIFIABLE"
            start, end = (
                (e["subject_id"], e["object_id"])
                if e["direction"] == 1
                else (e["object_id"], e["subject_id"])
            )
            if last and start != last:
                return "INSUFFICIENT_EVIDENCE"
            last = end
        return (
            "SUPPORTED"
            if text == (e["object"] if e["direction"] == 1 else e["subject"])
            else "INSUFFICIENT_EVIDENCE"
        )
    if not generated:
        return "SUPPORTED" if quotes == [text] else "INSUFFICIENT_EVIDENCE"
    combined = " ".join(quotes)
    identifiers = lambda t: set(re.findall(ID, t))
    numbers = lambda t: set(re.findall(r"\b\d+(?:[.,]\d+)?\b", t))
    if not identifiers(text) <= identifiers(combined) or not numbers(text) <= numbers(
        combined
    ):
        return "INSUFFICIENT_EVIDENCE"
    neg = lambda t: bool(set(tokens(t)) & {"not", "never", "no", "neither"})
    if neg(text) != neg(combined):
        return "CONTRADICTED"
    if not words(text) & words(combined) and not identifiers(text):
        return "INSUFFICIENT_EVIDENCE"
    if any(not set(tokens(q)) & set(tokens(text + " " + question)) for q in quotes):
        return "INSUFFICIENT_EVIDENCE"
    if not env("VERIFY_MODEL"):
        return "UNVERIFIABLE"
    verdict = chat(
        "VERIFY",
        'Is the single claim relevant and entailed by the cited evidence? Reject unrelated citations, contradictions and extra assumptions. Return {"supported":true} or {"supported":false}.',
        dict(
            question=question,
            claim=text,
            citations=quotes,
            context=[c["quote"] for c in source.values()],
        ),
    )
    return "SUPPORTED" if verdict.get("supported") is True else "INSUFFICIENT_EVIDENCE"


def release(st, citations, claims, generated):
    source = {c["id"]: c for c in citations}
    w = st["w"]
    with db(w) as s:
        rows = {
            r.id: r
            for r in s.scalars(
                active(w).where(Chunk.id.in_({c["chunk_id"] for c in citations}))
            )
        }
    kept = []
    results = []
    for i, (text, refs) in enumerate(claims[:12], 1):
        path = (
            st["evidence_paths"][0]
            if len(refs) > 1 and not generated and st["evidence_paths"]
            else None
        )
        status = validate(
            text,
            refs,
            source,
            rows,
            path=path,
            generated=generated,
            question=st["q"],
            conflict=st["analysis"].get("conflict"),
        )
        if path and len(kept) != len(path):
            status = "INSUFFICIENT_EVIDENCE"
        results.append(
            dict(
                claim_id=str(i),
                status=status,
                citation_ids=refs,
                confidence="exact"
                if status == "SUPPORTED" and not generated
                else "model_assessed"
                if status == "SUPPORTED"
                else "unconfirmed",
                evidence_type="path" if path else "entailment" if generated else "span",
            )
        )
        if status == "SUPPORTED":
            kept.append((text, refs))
    if not results:
        results.append(
            dict(
                claim_id=None,
                status="CONTRADICTED"
                if st["analysis"].get("conflict")
                else "INSUFFICIENT_EVIDENCE",
                confidence="unconfirmed",
                citation_ids=[],
            )
        )
    if not generated and len(kept) != len(claims):
        kept = []
    return kept, results
