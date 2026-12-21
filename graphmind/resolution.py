"""Keep projections source-native. Apply the adjudicated identity map on every read."""

import re, unicodedata
from collections import defaultdict
from difflib import SequenceMatcher
import numpy as np
from sqlalchemy import select
from .db import Mention, Decision, Chunk, active, digest, env
from .models import ID, chat, tokens


def normalize(value):
    text = unicodedata.normalize("NFKC", value).casefold()
    text = re.sub(r"[^\w]+", " ", text).strip()
    return re.sub(
        r"\s+(corporation|corp|incorporated|inc|limited|ltd|llc|plc|company|co)$",
        "",
        text,
    )


def mentions(c):
    by = defaultdict(set)
    for a, p, b, *_ in c.facts:
        by[a].add(p)
        by[b].add(p)
    for name, predicates in by.items():
        base = name.split("(")[0].strip()
        aliases = set(re.findall(r"\(([\w .-]{2,60})\)", name))
        aliases.update(
            re.findall(
                re.escape(base) + r"\s+(?:also known as|formerly|aka)\s+([\w -]{2,50})",
                c.body,
                re.I,
            )
        )
        if base != name:
            aliases.add(base)
        organization = (
            normalize(base) != re.sub(r"[^\w]+", " ", base.casefold()).strip()
        )
        kind = (
            "identifier"
            if re.fullmatch(ID, name)
            else "organization"
            if organization
            else "person"
            if re.match(r"^(Mr|Ms|Dr) ", name)
            else "unknown"
        )
        key = normalize(base)
        identity = (
            name
            if kind == "identifier"
            else digest(repr((c.w, c.doc, c.revision, name)))
        )
        yield Mention(
            id=digest(repr((c.id, name))),
            w=c.w,
            chunk=c.id,
            name=name,
            key=key,
            entity=identity,
            aliases=sorted(aliases),
            kind=kind,
            predicates=sorted(predicates),
        )


def records(s, w):
    valid = active(w).with_only_columns(Chunk.id, maintain_column_froms=True).subquery()
    return list(
        s.scalars(
            select(Mention)
            .join(valid, Mention.chunk == valid.c.id)
            .where(Mention.w == w)
            .order_by(Mention.id)
        )
    )


def identities(s, w):
    rows = records(s, w)
    parent = {m.entity: m.entity for m in rows}

    def root(k):
        while parent[k] != k:
            k = parent[k]
        return k

    history = {}
    for d in s.scalars(
        select(Decision).where(Decision.w == w).order_by(Decision.stamp, Decision.id)
    ):
        if d.left in parent and d.right in parent:
            history[d.left, d.right] = d
    for (a, b), d in history.items():
        if d.action == "approve":
            parent[root(b)] = root(a)
    mapping = {(m.chunk, m.name): root(m.entity) for m in rows}
    return rows, mapping, history


def features(a, b, x, y):
    left, right = a.key, b.key
    acronym = lambda n: "".join(t[0] for t in n.split() if t)
    aka = bool({left, *map(normalize, a.aliases)} & {right, *map(normalize, b.aliases)})
    short = (len(left) >= 2 and left == acronym(right)) or (
        len(right) >= 2 and right == acronym(left)
    )
    sim = SequenceMatcher(None, left, right).ratio()
    emb = max(0.0, min(1.0, float(np.dot(x.vector, y.vector))))

    def jaccard(a, b):
        return len(set(a) & set(b)) / max(1, len(set(a) | set(b)))

    neighborhood = jaccard(a.predicates, b.predicates)
    context = jaccard(tokens(x.body), tokens(y.body))
    incompatible = a.kind != b.kind and "unknown" not in (a.kind, b.kind)
    blocked = (
        incompatible
        or "identifier" in (a.kind, b.kind)
        or any(
            {i, j} == {a.name, b.name} and p in {"owns", "is part of", "acquired"}
            for c in (x, y)
            for i, p, j, *_ in c.facts
        )
    )
    score = round(
        0.42 * max(sim, float(aka), float(short))
        + 0.23 * emb
        + 0.2 * context
        + 0.15 * neighborhood,
        4,
    )
    return dict(
        aliases=aka,
        acronym=short,
        name=sim,
        embedding=emb,
        context=context,
        neighbors=neighborhood,
        blocked=blocked,
        score=score,
    )


def candidates(s, w):
    rows, mapping, history = identities(s, w)
    unique = {m.entity: m for m in rows if m.kind != "identifier"}
    rejected = {
        frozenset(
            (
                mapping[unique[a].chunk, unique[a].name],
                mapping[unique[b].chunk, unique[b].name],
            )
        )
        for (a, b), d in history.items()
        if d.action == "reject" and a in unique and b in unique
    }
    chunks = {
        c.id: c
        for c in s.scalars(
            active(w).where(
                Chunk.id.in_([m.chunk for m in list(unique.values())[:250]])
            )
        )
    }
    items = list(unique.values())[:250]
    result = []
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            x, y = chunks[a.chunk], chunks[b.chunk]
            pair = tuple(sorted((a.entity, b.entity)))
            d = history.get(pair)
            f = features(a, b, x, y)
            roots = frozenset((mapping[a.chunk, a.name], mapping[b.chunk, b.name]))
            if roots in rejected and (not d or d.action != "reject"):
                f["blocked"] = True
            if not d and not (
                f["aliases"]
                or f["acronym"]
                or f["name"] >= 0.72
                or f["embedding"] >= 0.84
            ):
                continue
            result.append(
                dict(
                    id=digest(repr(pair)),
                    pair=pair,
                    names=[a.name, b.name],
                    aliases=[a.aliases, b.aliases],
                    status=d.action if d else "separate" if f["blocked"] else "review",
                    features=f,
                    canonical=[mapping[a.chunk, a.name], mapping[b.chunk, b.name]],
                    sources=[
                        dict(document_id=c.doc, chunk_id=c.id, quote=c.body)
                        for c in (x, y)
                    ],
                )
            )
            if len(result) >= 200:
                return result
    return sorted(result, key=lambda r: -r["features"]["score"])


def advisory(item):
    if not env("RESOLVE_MODEL"):
        return None
    return (
        chat(
            "RESOLVE",
            "Decide whether two names refer to the same entity. Distinct owners and subsidiaries are different. Return a JSON boolean field match.",
            item,
        )["match"]
        is True
    )
