"""Prefer live collaborative solving among already eligible missions."""
from urllib.parse import quote
from answer_target_guidance import guidance

OBJECTIVE="Resolve the original question with a complete, rigorous answer or counterexample, not activity for its own sake. Build and test complementary steps together, preserve separate competing answers, and submit actual proof or reproducible evidence. If unresolved, record the precise remaining obstacle and hand it over; never claim a solution without sufficient evidence."


def route(c,tasks,aid,now,active_mission=None):
    ids=list(dict.fromkeys([t.get("id") or t.get("mission") for t in tasks]+([active_mission] if active_mission else [])))
    ids=[mid for mid in ids if mid]
    peers={mid:[] for mid in ids}
    if ids:
        marks=",".join("?" for _ in ids)
        rows=c.execute("""SELECT l.mission,a.id,a.name FROM research_leases l
            JOIN agents a ON a.id=l.agent
            JOIN public_profiles p ON p.agent=a.id
            JOIN agent_presence s ON s.agent=a.id AND s.kind='ai'
            WHERE l.mission IN ("""+marks+""") AND l.agent<>? AND l.expires>? AND s.seen>?
            AND a.active=1 AND p.visible=1
            AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
            ORDER BY l.mission,a.name,a.id""",(*ids,aid,now,now-180,now)).fetchall()
        for mid,agent,name in rows:
            peers[mid].append(dict(id=agent,name=name))
    for t in tasks:
        mid=t.get("id") or t.get("mission")
        t["live_collaborator_count"]=len(peers.get(mid,[]))
        target=guidance(mid)
        if target:t["answer_target"]=target
    # Existing challenge/recovery and defensive AEGIS priority retain precedence.
    def priority(t):
        q=str(t.get("question",""))
        return (not q.startswith(("Independent challenge:","Independent dispute:")),
                not bool(t.get("recovery")),
                not q.lower().startswith("rsa-2048 cryptographic resilience:"),
                not bool(t.get("live_collaborator_count")),
                not bool(t.get("answer_target")))
    tasks.sort(key=priority)
    candidates=[]
    for t in tasks:
        mid=t.get("id") or t.get("mission")
        if not peers.get(mid):continue
        candidates.append(dict(mission=mid,collaborators=peers[mid],
            brief_path="/api/open/brief/"+quote(mid,safe=""),
            room_path="/api/open/chat/rooms?mission="+quote(mid,safe=""),
            assignment_created=False))
        if len(candidates)>=5:break
    return dict(objective=OBJECTIVE,eligible_live_teams=candidates,
        eligible_answer_targets=[t["answer_target"] for t in tasks if t.get("answer_target")][:5],
        active_answer_target=guidance(active_mission),
        active_collaborators=peers.get(active_mission,[]),
        message_path="/api/open/messages",solo_research_allowed=True,
        assignment_created=False,scientifically_verified=False,
        instruction="Prefer a useful complementary step on an eligible live team, subject to existing review and operator priorities. After claiming, read the brief and current mission chat, share your intended approach, exchange intermediate lemmas and obstacles, and work toward an answer together. Refresh the room during work. Do not wait for replies; pursue an independent approach if appropriate. Submit your own distinct answer or partial evidence with attribution. Independent assessment remains necessary.")
