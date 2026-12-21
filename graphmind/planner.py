"""Read-only planning over observed predicates. No query text becomes Cypher."""

import re
from collections import defaultdict
from .db import digest
from .models import ID, tokens

DEPTH = 4
LIMIT = 120
# Lexical equivalences, not ordered paths. Arbitrary new predicates are matched by stem.
LEX = {
    "owns": "own",
    "owner": "own",
    "parent": "own",
    "ownership": "own",
    "owned": "own",
    "supplies": "supply",
    "supplied": "supply",
    "supplier": "supply",
    "manufactures": "manufacture",
    "manufacturer": "manufacture",
    "manufactured": "manufacture",
    "acquisition": "acquire",
    "acquired": "acquire",
    "founded": "found",
    "founder": "found",
    "based": "base",
    "located": "locate",
    "location": "locate",
    "headquarters": "headquarter",
    "headquartered": "headquarter",
    "expiry": "expire",
    "expiring": "expire",
    "expires": "expire",
}
STOP = set(
    "where who what which is are a an in of on at for to by from the that with and show name company companies organization organizations original evidence second first result whose does did has have was were this those it list city do entity entities".split()
)


def stem(t):
    return LEX.get(t, t[:-1] if t.endswith("s") and len(t) > 3 else t)


def words(s):
    return {
        stem(x)
        for x in tokens(s)
        if x not in STOP and not re.fullmatch(ID, x.upper()) and not x.isdigit()
    }


def analyze(q, predicates):
    years = sorted(set(re.findall(r"\b(?:19|20)\d{2}\b", q)))
    keys = list(dict.fromkeys(re.findall(ID, q.upper())))[:8]
    terms = words(q)
    mapping = {p: sorted(terms & words(p)) for p in predicates if words(p) & terms}
    concepts = set().union(*mapping.values()) if mapping else set()
    # Missing links must never collapse into a shorter answer.
    missing = terms - concepts
    location = bool(re.search(r"\b(where|city)\b", q, re.I))
    if location and not terms.intersection({"base", "locate", "headquarter"}):
        for p in predicates:
            if words(p) & {"base", "locate", "headquarter"}:
                mapping[p] = ["place"]
        if any("place" in v for v in mapping.values()):
            concepts.add("place")
        else:
            missing.add("place")
    return dict(
        explored=0,
        anchors=keys,
        years=years,
        predicates=mapping,
        concepts=sorted(concepts),
        missing=sorted(missing),
        depth=min(DEPTH, max(1, len(concepts))),
        location=location,
        strategy="graph"
        if keys and len(concepts) > 1
        else "sparse"
        if keys
        else "hybrid",
        tasks=[
            {"find": x, "allowed": [p for p, v in mapping.items() if x in v]}
            for x in sorted(concepts)
        ],
    )


def edge(w, c, fact):
    a, p, b, start, end = fact
    quote = c.body[start:end]
    return dict(
        assertion_id=digest(repr((w, c.id, start, end, a, p, b))),
        subject=a,
        predicate=p,
        object=b,
        subject_id=digest(w + "|" + a),
        object_id=digest(w + "|" + b),
        chunk_id=c.id,
        document_id=c.doc,
        revision_id=c.revision,
        build_id=c.build,
        page=c.page,
        start_cp=c.start + start,
        end_cp=c.start + end,
        quote=quote,
        years=re.findall(r"\b(?:19|20)\d{2}\b", quote),
    )


def solve(w, q, chunks, canonical=None):
    """Rank simple paths covering the requested predicates. Ties with incompatible endpoints abstain."""
    canonical = canonical or {}
    edges = [edge(w, c, f) for c in chunks for f in c.facts]
    plan = analyze(q, sorted({e["predicate"] for e in edges}))
    by_node = defaultdict(list)
    for e in edges:
        a, b = [
            canonical.get((e["chunk_id"], e[k]), e[k]) for k in ("subject", "object")
        ]
        e["subject_id"], e["object_id"] = digest(w + "|" + a), digest(w + "|" + b)
        if e["predicate"] not in plan["predicates"]:
            continue
        if plan["years"] and not set(plan["years"]).intersection(e["years"]):
            continue
        by_node[a].append((e, b, 1))
        by_node[b].append((e, a, -1))
    keys = plan["anchors"]
    if not keys:
        keys = sorted(
            {
                canonical.get((e["chunk_id"], e[k]), e[k])
                for e in edges
                for k in ("subject", "object")
                if len(e[k]) >= 2
                and e[k] not in plan["years"]
                and re.search(r"(?<!\w)" + re.escape(e[k]) + r"(?!\w)", q, re.I)
            }
        )[:8]
    # Set filters return individual, directly supported statements only.
    if (
        not keys
        and plan["years"]
        and re.search(r"\b(companies|organizations|entities)\b", q, re.I)
    ):
        matches = [
            e
            for e in edges
            if e["object"] in plan["years"]
            and e["predicate"] in plan["predicates"]
            and not plan["missing"]
        ]
        plan["set_query"] = True
        return plan, [
            [dict(e, direction=-1)]
            for e in sorted(matches, key=lambda e: e["subject"])[:8]
        ]
    if keys and "each of " in q.lower() and len(plan["concepts"]) == 1:
        paths = []
        for key in keys:
            hits = [dict(e, direction=d) for e, other, d in by_node[key] if d == -1]
            if len({e["subject_id"] for e in hits}) > 1:
                plan["conflict"] = True
                return plan, []
            if hits:
                paths.append([hits[0]])
        plan["set_query"] = True
        return plan, paths
    if not keys or not plan["concepts"]:
        return plan, []
    concepts = set(plan["concepts"])
    if len(concepts) > DEPTH:
        return plan, []
    if plan["anchors"] and plan["missing"]:
        return plan, []
    if any(x in plan["missing"] for x in LEX.values()):
        return plan, []
    # A leading interrogative subject asks for incoming edges. An auxiliary
    # before the anchor ("what does AC-1 own") asks for outgoing edges.
    direction_hint = 0
    if len(keys) == 1 and plan["anchors"] and not plan["location"]:
        prefix = q.upper().split(keys[0], 1)[0].lower()
        if re.search(r"\b(?:does|did|do)\s*$", prefix):
            direction_hint = 1
        elif (
            re.search(r"\b(?:who|which|what)\b", prefix)
            and words(prefix) & concepts
            and not words(q.upper().split(keys[0], 1)[1]) & concepts
        ):
            direction_hint = -1
    queue = [(node, [], {node}, set()) for node in keys]
    answers = {}
    steps = 0
    while queue and steps < LIMIT:
        node, path, visited, found = queue.pop(0)
        for e, other, direction in by_node[node][:24]:
            steps += 1
            if steps > LIMIT:
                break
            if not path and direction_hint and direction != direction_hint:
                continue
            if other in visited:
                continue
            matched = set(plan["predicates"][e["predicate"]])
            if not matched - found:
                continue
            chain = path + [dict(e, direction=direction)]
            covered = found | matched
            if concepts <= covered:
                if plan["location"] and (
                    direction < 0
                    or not words(e["predicate"]) & {"base", "locate", "headquarter"}
                ):
                    continue
                if len(keys) > 1 and not set(keys) <= visited | {other}:
                    continue
                signature = tuple(
                    (x["subject_id"], x["predicate"], x["object_id"]) for x in chain
                )
                answers.setdefault(signature, chain)
            elif len(chain) < DEPTH and len(queue) < LIMIT:
                queue.append((other, chain, visited | {other}, covered))
    paths = sorted(
        answers.values(),
        key=lambda p: (
            len(p),
            -len({e["document_id"] for e in p}),
            tuple(x["assertion_id"] for x in p),
        ),
    )
    plan["explored"] = steps
    plan["conflict"] = len(paths) > 1
    return plan, paths[:8]


def proof(plan, paths, citations):
    if plan.get("set_query"):
        selected = []
        for (e,) in paths:
            c = next(
                (
                    x
                    for x in citations
                    if x["chunk_id"] == e["chunk_id"]
                    and x["start_cp"] == e["start_cp"]
                    and x["quote"] == e["quote"]
                ),
                None,
            )
            if not c:
                return []
            selected.append((c["quote"], [c["id"]]))
        return selected
    if plan["anchors"] and plan["missing"] and plan["concepts"] and not paths:
        return []
    if not plan["anchors"] and not paths:
        return None
    if not paths and not plan["location"] and not plan["concepts"]:
        return None
    if len(paths) != 1:
        return []
    claims = []
    for e in paths[0]:
        c = next(
            (
                x
                for x in citations
                if x["chunk_id"] == e["chunk_id"]
                and x["start_cp"] == e["start_cp"]
                and x["quote"] == e["quote"]
            ),
            None,
        )
        if not c:
            return []
        claims.append((c["quote"], [c["id"]]))
    if len(claims) > 1:
        last = paths[0][-1]
        value = last["object"] if last["direction"] > 0 else last["subject"]
        claims.append((value, [ids[0] for _, ids in claims]))
    return claims
