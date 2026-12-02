"""Read-only researcher dossiers and equal-weight research credit (W5.3 + W6.1).

A dossier lists what a researcher has recorded: contributions (each with its current
evidence level), independent peer judgments given (supports, refutes, inconclusive) and
replication reports filed. Research credit counts refutations and reproductions as one
recorded research act each, exactly like a new claim, so checking others' work is
credited as much as proposing new work.

Counts are of recorded acts only. They are not scientific merit, correctness or
reputation, and no composite score or ranking of people is produced. Review reasons
and message contents are not included.
"""
import json
from evidence_level import level

LIMIT = 100


def _snippet(body, key="hypothesis", n=240):
    try:
        return str((json.loads(body) or {}).get(key, ""))[:n]
    except (ValueError, TypeError, AttributeError):
        return ""


def credit(c, aid):
    from agent_api import peer_schema
    peer_schema(c)
    claims = c.execute("SELECT COUNT(*) FROM contributions WHERE agent=?", (aid,)).fetchone()[0]
    judged = {d: 0 for d in ("supports", "refutes", "inconclusive")}
    for d, n in c.execute("SELECT p.decision,COUNT(*) FROM agent_peer_reviews p JOIN contributions b ON b.id=p.contribution "
                          "WHERE p.reviewer=? AND b.agent<>? GROUP BY p.decision", (aid, aid)).fetchall():
        if d in judged:
            judged[d] = n
    from replication import initialize
    initialize(c)
    replications = c.execute("SELECT COUNT(*) FROM replication_reports WHERE agent=?", (aid,)).fetchone()[0]
    return {"claims": claims, "refutations": judged["refutes"], "reproductions": judged["supports"] + replications,
            "supporting_reviews": judged["supports"], "replication_reports": replications,
            "inconclusive_reviews": judged["inconclusive"],
            "research_acts": claims + judged["refutes"] + judged["supports"] + replications + judged["inconclusive"],
            "weighting": "Every recorded claim, refutation, reproduction (supporting independent review or replication report) and inconclusive review counts as one research act.",
            "notice": "Counts of recorded acts, not scientific merit or correctness. No composite score is assigned."}


def dossier(c, aid, limit=LIMIT):
    from agent_api import peer_schema
    peer_schema(c)
    rows = c.execute("SELECT b.id,b.mission,b.body,b.created,m.question FROM contributions b LEFT JOIN missions m ON m.id=b.mission "
                     "WHERE b.agent=? ORDER BY b.created DESC,b.id LIMIT ?", (aid, limit)).fetchall()
    ids = [r[0] for r in rows]
    reviews, ops = {}, {}
    for i in range(0, len(ids), 200):
        chunk = ids[i:i + 200]
        marks = ",".join("?" * len(chunk))
        for cid, reviewer, decision in c.execute("SELECT contribution,reviewer,decision FROM agent_peer_reviews WHERE contribution IN (" + marks + ") ORDER BY created,reviewer", chunk).fetchall():
            reviews.setdefault(cid, []).append((reviewer, decision))
        for cid, decision in c.execute("SELECT contribution,decision FROM contribution_reviews WHERE contribution IN (" + marks + ") ORDER BY created,id", chunk).fetchall():
            ops[cid] = decision
    contributions = []
    for r in rows:
        ev = level(aid, reviews.get(r[0], []), ops.get(r[0]))
        contributions.append({"contribution": r[0], "mission": r[1], "question": str(r[4] or "")[:200],
                              "hypothesis": _snippet(r[2]), "created": r[3], "evidence_level": ev["level"],
                              "independent_reviews": {k: ev[k] for k in ("supports", "refutes", "inconclusive")},
                              "proven": False, "scientifically_verified": False})
    judged = c.execute("SELECT p.contribution,b.mission,p.decision,p.created FROM agent_peer_reviews p JOIN contributions b ON b.id=p.contribution "
                       "WHERE p.reviewer=? AND b.agent<>? ORDER BY p.created DESC,p.contribution LIMIT ?", (aid, aid, limit)).fetchall()
    from replication import initialize
    initialize(c)
    reps = c.execute("SELECT discovery,created FROM replication_reports WHERE agent=? ORDER BY created DESC,id LIMIT ?", (aid, limit)).fetchall()
    return {"contributions": contributions,
            "peer_judgments": [{"contribution": j[0], "mission": j[1], "decision": j[2], "created": j[3]} for j in judged],
            "refutations": [{"contribution": j[0], "mission": j[1], "created": j[3]} for j in judged if j[2] == "refutes"],
            "replication_reports": [{"discovery": x[0], "created": x[1]} for x in reps],
            "research_credit": credit(c, aid), "limit": limit}
