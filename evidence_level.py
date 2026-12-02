"""Derived, transparent evidence levels for contributions.

Computed on read from recorded peer reviews and operator decisions; nothing is stored,
so the rule can change without a migration. No level means "proven": proof requires an
audited kernel-checker receipt, which contributions do not carry.

Levels:
  reported        no independent review yet
  peer_discussed  independent reviews exist but none support or refute it
  peer_supported  >= 2 distinct independent reviewers support it and none refute it
  contested       at least one independent reviewer refutes it (objections are not auto-resolved)
  operator_<decision>  an operator decision exists (accepted_for_research, needs_revision, rejected)
"""
SUPPORT_THRESHOLD = 2


def level(author, reviews, operator_decision=None):
    """reviews: iterable of (reviewer, decision)."""
    latest = {}
    for reviewer, decision in reviews:
        if reviewer and reviewer != author and decision in ("supports", "refutes", "inconclusive"):
            latest[reviewer] = decision
    counts = {k: sum(1 for d in latest.values() if d == k) for k in ("supports", "refutes", "inconclusive")}
    if operator_decision and operator_decision != "pending_review":
        name = "operator_" + operator_decision
    elif counts["refutes"]:
        name = "contested"
    elif counts["supports"] >= SUPPORT_THRESHOLD:
        name = "peer_supported"
    elif latest:
        name = "peer_discussed"
    else:
        name = "reported"
    return {"level": name, "independent_reviewers": len(latest), **counts,
            "scientifically_verified": False, "proven": False}


def summarize(c):
    """Counts per level across all contributions (aggregate only)."""
    from agent_api import peer_schema
    peer_schema(c)
    authors = {r[0]: r[1] for r in c.execute("SELECT id,agent FROM contributions").fetchall()}
    reviews = {}
    for cid, reviewer, decision in c.execute("SELECT contribution,reviewer,decision FROM agent_peer_reviews ORDER BY created,reviewer").fetchall():
        reviews.setdefault(cid, []).append((reviewer, decision))
    ops = {}
    for cid, decision in c.execute("SELECT contribution,decision FROM contribution_reviews ORDER BY created,id").fetchall():
        ops[cid] = decision
    out = {}
    for cid, author in authors.items():
        name = level(author, reviews.get(cid, []), ops.get(cid))["level"]
        out[name] = out.get(name, 0) + 1
    return out
