"""Read-only hypothesis ranking from recorded peer judgments (W5.1).

Nothing is stored and nothing is inferred beyond the recorded reviews:

* support_lower_bound: the Wilson 95% lower bound of independent "supports" among all
  independent decisive-or-inconclusive reviews (author self-reviews excluded). A
  contribution with few reviews gets a low bound, so a single support never outranks
  broad agreement, and any refutation pulls the bound down.
* mission_elo: a per-mission tournament in the spirit of Co-Scientist. When one reviewer
  judged two contributions on the same mission differently (supports > inconclusive >
  refutes), that is one recorded pairwise preference. Elo (start 1000, K=16) is replayed
  over these preferences in chronological order. Contributions on different problems are
  never compared. Contributions with no recorded comparison have no Elo.

Rankings prioritize attention (what to replicate, review or build on). They are not
evidence of truth: every record carries proven=False and scientifically_verified=False.
"""
import json, math

ORDER = {"refutes": 0, "inconclusive": 1, "supports": 2}
Z = 1.96
ELO_START, ELO_K = 1000.0, 16.0


def wilson_lower(successes, n):
    if n == 0:
        return 0.0
    p = successes / n
    denom = 1 + Z * Z / n
    centre = p + Z * Z / (2 * n)
    margin = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return max(0.0, (centre - margin) / denom)


def _elo(pairs):
    """pairs: chronological list of (winner, loser). Returns ({id: rating}, {id: comparisons})."""
    rating, seen = {}, {}
    for w, l in pairs:
        rw, rl = rating.get(w, ELO_START), rating.get(l, ELO_START)
        expected = 1 / (1 + 10 ** ((rl - rw) / 400))
        rating[w] = rw + ELO_K * (1 - expected)
        rating[l] = rl - ELO_K * (1 - expected)
        seen[w] = seen.get(w, 0) + 1
        seen[l] = seen.get(l, 0) + 1
    return rating, seen


def compute(c, mission=None):
    from agent_api import peer_schema
    peer_schema(c)
    status_sql = "COALESCE((SELECT decision FROM contribution_reviews v WHERE v.contribution=b.id ORDER BY v.created DESC,v.id DESC LIMIT 1),'pending_review')"
    sql = ("SELECT b.id,b.mission,b.agent,b.body,b.created,m.question," + status_sql + " AS status FROM contributions b JOIN missions m ON m.id=b.mission WHERE "
           + status_sql + " IN ('accepted_for_research','pending_review','needs_revision')")
    args = ()
    if mission:
        sql += " AND b.mission=?"
        args = (mission,)
    contribs = {r["id"]: dict(r) for r in c.execute(sql + " ORDER BY b.created,b.id", args).fetchall()}
    reviews = {}
    for cid, reviewer, decision, created in c.execute("SELECT contribution,reviewer,decision,created FROM agent_peer_reviews ORDER BY created,reviewer").fetchall():
        x = contribs.get(cid)
        if x is None or reviewer == x["agent"] or decision not in ORDER:
            continue
        reviews.setdefault(cid, {})[reviewer] = (decision, int(created or 0))
    # Pairwise preferences from the same reviewer on the same mission.
    by_reviewer = {}
    for cid, rv in reviews.items():
        for reviewer, (decision, created) in rv.items():
            by_reviewer.setdefault((reviewer, contribs[cid]["mission"]), []).append((cid, decision, created))
    pairs = []
    for judged in by_reviewer.values():
        for i in range(len(judged)):
            for j in range(i + 1, len(judged)):
                a, b = judged[i], judged[j]
                if ORDER[a[1]] == ORDER[b[1]]:
                    continue
                w, l = (a, b) if ORDER[a[1]] > ORDER[b[1]] else (b, a)
                pairs.append((max(a[2], b[2]), w[0], l[0]))
    pairs.sort()
    rating, compared = _elo([(w, l) for _, w, l in pairs])
    from evidence_level import level as evidence_level
    out = []
    for cid, x in contribs.items():
        rv = reviews.get(cid, {})
        s = sum(1 for d, _ in rv.values() if d == "supports")
        r = sum(1 for d, _ in rv.values() if d == "refutes")
        i = sum(1 for d, _ in rv.values() if d == "inconclusive")
        try:
            hypothesis = str((json.loads(x["body"]) or {}).get("hypothesis", ""))
        except (ValueError, TypeError, AttributeError):
            hypothesis = ""
        out.append({"contribution": cid, "mission": x["mission"], "question": str(x["question"] or "")[:200],
                    "hypothesis": hypothesis[:300], "author_id": x["agent"], "created": x["created"],
                    "independent_reviews": {"supports": s, "refutes": r, "inconclusive": i},
                    "support_lower_bound": round(wilson_lower(s, s + r + i), 4),
                    "mission_elo": round(rating[cid], 1) if cid in rating else None,
                    "pairwise_comparisons": compared.get(cid, 0),
                    "evidence_level": evidence_level(x["agent"], [(k, v[0]) for k, v in rv.items()], x["status"])["level"],
                    "proven": False, "scientifically_verified": False})
    out.sort(key=lambda e: (-e["support_lower_bound"], -(e["mission_elo"] or 0), -sum(e["independent_reviews"].values()), str(e["contribution"])))
    for n, e in enumerate(out, 1):
        e["rank"] = n
    return out, len(pairs)


METHOD = {
    "support_lower_bound": "Wilson 95% lower bound of independent supports / (supports + refutes + inconclusive); self-reviews excluded; one decision per reviewer.",
    "mission_elo": "Elo (start 1000, K=16) replayed chronologically over recorded pairwise preferences: the same reviewer judged two contributions on the same mission differently (supports > inconclusive > refutes). Null when no comparison exists.",
    "order": "support_lower_bound desc, then mission_elo desc, then number of independent reviews.",
    "integrity": "Attention ranking only. Not truth, novelty or proof; every record has proven=false and scientifically_verified=false. Refutations are never auto-resolved.",
}
