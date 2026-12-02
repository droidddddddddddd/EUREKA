"""Bounded event reads for discovery pages (W3b).

discovery_lifecycle.enrich only iterates 'Discovery assessment' events and, for each
candidate's mission, a fixed set of related roles. So instead of reading the whole
events table, read the newest candidate assessments plus only those related roles for
those missions. For up to ASSESSMENT_LIMIT candidates the enriched records are identical
to a full scan (tested); older candidates beyond the limit are not listed.
Backed by additive indexes events(role,id) and events(mission,role,id).
"""
ASSESSMENT_LIMIT = 500
RELATED_ROLES = ("Breakthrough challenge", "Independent analysis", "Discovery impact",
                 "Human review submission", "Discovery disposition", "Literature")


def ensure_indexes(c):
    c.execute("CREATE INDEX IF NOT EXISTS events_role_id ON events(role,id)")
    c.execute("CREATE INDEX IF NOT EXISTS events_mission_role_id ON events(mission,role,id)")


def discovery_events(c, limit=None):
    ensure_indexes(c)
    rows = [dict(x) for x in c.execute("SELECT * FROM events WHERE role='Discovery assessment' ORDER BY id DESC LIMIT ?",
                                       (limit or ASSESSMENT_LIMIT,)).fetchall()]
    missions = sorted({r["mission"] for r in rows if r["mission"] is not None})
    roles = ",".join("?" for _ in RELATED_ROLES)
    for i in range(0, len(missions), 200):
        chunk = missions[i:i + 200]
        marks = ",".join("?" for _ in chunk)
        rows += [dict(x) for x in c.execute("SELECT * FROM events WHERE role IN (" + roles + ") AND mission IN (" + marks + ")",
                                            (*RELATED_ROLES, *chunk)).fetchall()]
    rows.sort(key=lambda e: e["id"])
    return rows


def records(c, limit=None):
    from discovery_lifecycle import enrich
    return enrich(discovery_events(c, limit))
