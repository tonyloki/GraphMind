from types import SimpleNamespace
from graphmind.models import extract
from graphmind.planner import solve, DEPTH, LIMIT


def row(i, text):
    return SimpleNamespace(
        id=str(i),
        doc=str(i),
        build="1",
        revision="1",
        start=0,
        body=text,
        page=1,
        facts=extract(text),
    )


def test_arbitrary_path():
    texts = [
        "LAB-1 funds UNIT-2.",
        "UNIT-2 licenses TECH-3.",
        "TECH-3 powers CAR-4.",
        "CAR-4 is based in Paris.",
    ]
    for n in range(1, 5):
        q = "LAB-1 " + " ".join(["funds", "licenses", "powers", "based"][:n])
        plan, paths = solve("w", q, [row(i, t) for i, t in enumerate(texts)])
        assert len(paths) == 1 and len(paths[0]) == n
        assert plan["explored"] <= LIMIT
    assert not solve(
        "w",
        "LAB-1 funds licenses powers based",
        [row(1, texts[0]), row(2, texts[2]), row(3, texts[3])],
    )[1]


def test_date_conflict():
    rows = [row(1, "LAB-1 owns TECH-1 in 2025."), row(2, "LAB-1 owns TECH-2 in 2026.")]
    assert solve("w", "What does LAB-1 own?", rows)[0]["conflict"]
    assert (
        solve("w", "What does LAB-1 own in 2025?", rows)[1][0][0]["object"] == "TECH-1"
    )
    assert not solve("w", "What does LAB-1 own in 2028?", rows)[1]
    plan, _ = solve(
        "w",
        "LAB-1 owns DETACH DELETE " + "owns " * 300,
        [row(i, f"LAB-1 owns TECH-{i}.") for i in range(300)],
    )
    assert (
        plan["depth"] <= DEPTH
        and plan["explored"] <= LIMIT
        and "DELETE" not in plan["predicates"]
    )


def test_resolution_signals():
    from graphmind.resolution import mentions, features

    def doc(n, t):
        c = row(n, t)
        c.w = "tenant"
        c.vector = [1.0, 0.0]
        return c, list(mentions(c))

    x, m = doc(1, "Acme Systems (AS) owns Acme Services.")
    y, n = doc(2, "AS owns DEVICE-1.")
    assert "AS" in m[0].aliases
    assert features(m[0], n[0], x, y)["aliases"]
    assert features(m[0], m[1], x, x)["blocked"]
    a, u = doc(3, "Acme Systems owns NODE-7.")
    b, v = doc(4, "Acme Systemz owns NODE-8.")
    assert features(u[0], v[0], a, b)["name"] > 0.8
    assert features(u[0], n[0], a, y)["acronym"]
    assert u[0].entity != doc(5, "Acme Systems owns NODE-7.")[1][0].entity


def test_claim_verification():
    from graphmind.verification import validate
    from graphmind.reason import citation

    c = row(2, "ORG-1 owns LAB-2.")
    s = citation(c, 0, len(c.body))

    def check(text, **kw):
        return validate(text, ["k"], {"k": s}, {c.id: c}, **kw)

    assert check(c.body) == "SUPPORTED"
    assert check("ORG-1 owns LAB-3.", generated=True) == "INSUFFICIENT_EVIDENCE"
    assert check("ORG-1 does not own LAB-2.", generated=True) == "CONTRADICTED"
    assert check("The ocean is blue.", generated=True) == "INSUFFICIENT_EVIDENCE"
    assert validate("test", [], {}, {}) == "INSUFFICIENT_EVIDENCE"
    assert validate(c.body, ["k"], {"k": s}, {}) == "UNVERIFIABLE"
    s["start_cp"] = 1
    assert check(c.body) == "UNVERIFIABLE"


def test_direction_and_unknown_bridge():
    facts = [row(1, "LAB-1 owns LAB-2."), row(2, "LAB-2 owns LAB-3.")]
    assert solve("w", "Who owns LAB-2?", facts)[1][0][0]["subject"] == "LAB-1"
    assert solve("w", "What does LAB-2 own?", facts)[1][0][0]["object"] == "LAB-3"
    assert not solve("w", "Who licenses the company that owns LAB-2?", facts)[1]


def test_fanout_cap():
    plan, paths = solve(
        "w",
        "What does LAB-1 own?",
        [row(i, f"LAB-1 owns TECH-{i}.") for i in range(300)],
    )
    assert 0 < plan["explored"] <= LIMIT and plan["conflict"] and len(paths) <= 8
