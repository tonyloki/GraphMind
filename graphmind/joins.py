"""Closed-world proof rules over explicit, positive source statements."""

import re

from .models import ID


def supplier_location(question, citations):
    # None means this rule is inapplicable. Empty results mean insufficient proof.
    anchors = re.findall(ID, question)
    if (
        len(anchors) != 1
        or not re.search(r"\bsuppl(?:ier|ies|ying)\b", question, re.IGNORECASE)
        or not re.search(
            r"\b(?:based|located|city|headquartered)\b", question, re.IGNORECASE
        )
    ):
        return None
    part = anchors[0]
    supply = {}
    for c in citations:
        m = re.fullmatch(f"({ID}) supplies " + re.escape(part) + r"[.]?", c["quote"])
        if m:
            supply[m[1]] = c
    if len(supply) != 1:
        return []
    company, first = next(iter(supply.items()))
    locations = {}
    for c in citations:
        m = re.fullmatch(
            re.escape(company)
            + r" (is based in|is located in|is headquartered in) ([A-Z][a-zA-Z'-]*(?: [A-Z][a-zA-Z'-]*){0,4})\.?",
            c["quote"],
        )
        if m:
            locations[m[2]] = (m[1], c)
    if len(locations) != 1:
        return []
    city, (predicate, second) = next(iter(locations.items()))
    if "headquartered" in question.lower() and "headquartered" not in predicate:
        return []
    if "based" in question.lower() and "based" not in predicate:
        return []
    return [
        (first["quote"], [first["id"]]),
        (second["quote"], [second["id"]]),
        (
            f"{company}, a supplier of {part}, {predicate} {city}.",
            [first["id"], second["id"]],
        ),
    ]


def chain_proof(question, citations):
    """Compose inverse ownership/supply and forward location predicates."""
    anchors = re.findall(ID, question)
    if len(anchors) != 1:
        return None
    nouns = re.findall(r"\b(owner|parent|supplier|manufacturer)\b", question.lower())
    if not nouns and re.fullmatch(
        r"where is "
        + re.escape(anchors[0])
        + r"(?: based| located| headquartered)?[?]?",
        question.strip(),
        re.I,
    ):
        direct = [
            c
            for c in citations
            if re.fullmatch(
                re.escape(anchors[0])
                + r" is (based|located|headquartered) in [A-Z][a-zA-Z '-]{0,80}\.?",
                c["quote"],
            )
        ]
        if len(direct) != 1:
            return []
        quote = direct[0]["quote"]
        if any(
            term in question.lower() and term not in quote
            for term in ("based", "located", "headquartered")
        ):
            return []
        return [(quote, [direct[0]["id"]])]
    if (
        not nouns
        or len(nouns) > 2
        or not re.search(
            r"\b(where|city|located|based|headquartered)\b", question, re.I
        )
    ):
        return None
    if len(nouns) == 1 and re.search(r"\bsupplies\b", question, re.I):
        nouns.append("supplier")
    predicates = {
        "owner": "owns",
        "parent": "owns",
        "supplier": "supplies",
        "manufacturer": "manufactures",
    }
    node = anchors[0]
    path = []
    visited = {node}
    for noun in reversed(nouns):
        predicate = predicates[noun]
        options = {}
        for c in citations:
            m = re.fullmatch(
                f"({ID}) {predicate} " + re.escape(node) + r"\.?", c["quote"]
            )
            if m:
                options[m[1]] = c
        if len(options) != 1:
            return []
        node, c = next(iter(options.items()))
        if node in visited:
            return []
        visited.add(node)
        path.append(c)
    targets = {}
    for c in citations:
        m = re.fullmatch(
            re.escape(node)
            + r" (is located in|is based in|is headquartered in) ([A-Z][a-zA-Z'-]*(?: [A-Z][a-zA-Z'-]*){0,4})\.?",
            c["quote"],
        )
        if m:
            targets[m[2]] = (c, m[1])
    if len(targets) != 1:
        return []
    city, (c, predicate) = next(iter(targets.items()))
    if any(
        word in question.lower() and word not in predicate
        for word in ("based", "located", "headquartered")
    ):
        return []
    path.append(c)
    desc = " of the ".join(nouns) + " of " + anchors[0]
    return [(c["quote"], [c["id"]]) for c in path] + [
        (f"{node}, the {desc}, {predicate} {city}.", [c["id"] for c in path])
    ]
