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
