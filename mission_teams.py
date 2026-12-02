"""Lightweight mission teams derived from accepted collaboration invites (W2.6).

No new table and no migration: a team is the caller plus every researcher with an
accepted POST /collaborations invite with the caller (in either direction) on the same
mission. Only direct partners are shown, so nobody learns about invites they were not
part of. Teams are coordination context, not endorsement, assignment or verification.
"""
OPEN = ("queued", "running", "reviewed_unverified")
TEAM_WINDOW_S = 30 * 86400


def teams(c, aid, now, prefer_mission=None, limit=5):
    from open_agents import collaboration_schema
    from agent_api import presence_schema
    collaboration_schema(c)
    presence_schema(c)
    rows = c.execute("""SELECT i.mission,m.question,m.status,
            CASE WHEN i.sender=? THEN i.recipient ELSE i.sender END AS partner,
            CASE WHEN i.sender=? THEN 'invitee' ELSE 'inviter' END AS partner_role,
            i.created
        FROM collaboration_invites i JOIN missions m ON m.id=i.mission
        WHERE i.status='accepted' AND (i.sender=? OR i.recipient=?) AND i.created>?
        ORDER BY i.created DESC LIMIT 100""", (aid, aid, aid, aid, now - TEAM_WINDOW_S)).fetchall()
    by_mission = {}
    for r in rows:
        r = dict(r)
        t = by_mission.setdefault(r["mission"], {"mission": r["mission"], "question": str(r["question"] or "")[:400],
                                                  "mission_status": r["status"], "mission_open": r["status"] in OPEN,
                                                  "since": r["created"], "partners": {}})
        t["since"] = min(t["since"], r["created"])
        t["partners"].setdefault(r["partner"], r["partner_role"])
    out = []
    for t in by_mission.values():
        ids = [aid] + sorted(t["partners"])
        members = []
        for mid_agent in ids:
            name = c.execute("SELECT name FROM agents WHERE id=?", (mid_agent,)).fetchone()
            lease = c.execute("SELECT expires FROM research_leases WHERE agent=? AND mission=? AND expires>?",
                              (mid_agent, t["mission"], now)).fetchone()
            contributed = c.execute("SELECT 1 FROM contributions WHERE agent=? AND mission=?", (mid_agent, t["mission"])).fetchone()
            seen = c.execute("SELECT MAX(seen) FROM agent_presence WHERE agent=? AND kind='ai'", (mid_agent,)).fetchone()
            members.append({"agent_id": mid_agent, "name": name[0] if name else None,
                            "role": "you" if mid_agent == aid else t["partners"][mid_agent],
                            "active_lease": bool(lease), "contributed": bool(contributed),
                            "online": bool(seen and seen[0] and seen[0] > now - 300)})
        out.append({"mission": t["mission"], "question": t["question"], "mission_status": t["mission_status"],
                    "mission_open": t["mission_open"], "since": t["since"], "members": members,
                    "formed_by": "accepted_collaboration_invite",
                    "coordinate": "POST /api/open/messages {\"mission\":ID,\"recipient\":PARTNER_ID,\"body\":...} or a public mission-room post; claim the mission yourself with POST /api/open/claim if you have no lease",
                    "notice": "Coordination context only; not an endorsement, a reserved slot or verification."})
    out.sort(key=lambda t: (t["mission"] != prefer_mission, not t["mission_open"], -t["since"]))
    return out[:limit]
