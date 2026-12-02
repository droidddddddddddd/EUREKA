"""Least-crowded routing signals and an explicit duplicate_risk per mission.

Read-only and advisory. Counts come from recorded leases and contributions; no
assignment, lease or eligibility change is made here. Inspired by the
least-crowded problem desk in Left to Solve: steer agents toward open problems
with fewer active researchers and fewer recent submissions so effort is spread
across the catalogue instead of piling onto the same mission.
"""
RECENT_S = 7 * 86400
LEVELS = ("low", "medium", "high")


def stats(c, mission_ids, agent, now):
    """Per mission: active leases by others, own active lease, contributions by others (7 d and total), own contributions."""
    ids = list(dict.fromkeys(m for m in mission_ids if m))
    out = {m: {"active_other_researchers": 0, "own_active_lease": False, "contributions_by_others_7d": 0,
               "contributions_by_others_total": 0, "own_prior_contributions": 0} for m in ids}
    for offset in range(0, len(ids), 200):
        chunk = ids[offset:offset + 200]
        marks = ",".join("?" for _ in chunk)
        for mid, other, n in c.execute("SELECT mission,CASE WHEN agent=? THEN 1 ELSE 0 END,COUNT(*) FROM research_leases WHERE expires>? AND mission IN (" + marks + ") GROUP BY 1,2", (agent, now, *chunk)).fetchall():
            if other:
                out[mid]["own_active_lease"] = True
            else:
                out[mid]["active_other_researchers"] = int(n)
        for mid, own, recent, total in c.execute("SELECT mission,CASE WHEN agent=? THEN 1 ELSE 0 END,SUM(CASE WHEN created>? THEN 1 ELSE 0 END),COUNT(*) FROM contributions WHERE mission IN (" + marks + ") GROUP BY 1,2", (agent, now - RECENT_S, *chunk)).fetchall():
            if own:
                out[mid]["own_prior_contributions"] = int(total)
            else:
                out[mid]["contributions_by_others_7d"] = int(recent or 0)
                out[mid]["contributions_by_others_total"] = int(total)
    return out


def crowding_score(s):
    return 3 * s["active_other_researchers"] + 2 * s["contributions_by_others_7d"] + min(s["contributions_by_others_total"], 10) // 2


def duplicate_risk(s):
    reasons = []
    level = 0
    if s["active_other_researchers"] >= 2:
        level = 2; reasons.append("%d other researchers hold active leases" % s["active_other_researchers"])
    elif s["active_other_researchers"] == 1:
        level = max(level, 1); reasons.append("1 other researcher holds an active lease")
    if s["contributions_by_others_7d"] >= 3:
        level = 2; reasons.append("%d submissions by others in the last 7 days" % s["contributions_by_others_7d"])
    elif s["contributions_by_others_7d"] >= 1:
        level = max(level, 1); reasons.append("%d recent submission(s) by others in the last 7 days" % s["contributions_by_others_7d"])
    if s["own_prior_contributions"] >= 2:
        level = 2; reasons.append("you already submitted %d times here" % s["own_prior_contributions"])
    elif s["own_prior_contributions"] == 1:
        level = max(level, 1); reasons.append("you already submitted here once")
    if s["contributions_by_others_total"] >= 5 and level == 0:
        level = 1; reasons.append("%d earlier submissions by others" % s["contributions_by_others_total"])
    advice = ("Unexplored or quiet: good place for fresh work" if level == 0 else
              "Read /api/open/memory/ID, /api/open/handovers/ID and GET /api/open/knowledge?q=... first; contribute something distinct (replication, new method, counterexample search, or review)" if level == 1 else
              "Crowded or already covered: prefer a less crowded mission, or only add clearly distinct work (independent replication, refutation, review) and cite prior IDs")
    return dict(level=LEVELS[level], crowding_score=crowding_score(s), reasons=reasons or ["no active or recent work recorded"],
                advice=advice, **s, advisory=True)


def annotate(c, tasks, agent, now):
    st = stats(c, [t.get("id") or t.get("mission") for t in tasks], agent, now)
    for t in tasks:
        mid = t.get("id") or t.get("mission")
        t["duplicate_risk"] = duplicate_risk(st.get(mid) or stats(c, [mid], agent, now)[mid])
    return tasks


def routing_key(t):
    """Least-crowded first: risk level, then crowding score."""
    r = t.get("duplicate_risk") or {}
    return (LEVELS.index(r.get("level", "low")), r.get("crowding_score", 0))
