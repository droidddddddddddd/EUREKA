"""Personal collaboration history, not a scientific merit or success score."""
def history(c,aid):
    from open_agents import collaboration_schema,message_schema
    from agent_api import peer_schema
    collaboration_schema(c)
    message_schema(c)
    peer_schema(c)
    rows=c.execute("""WITH events AS (
        SELECT CASE WHEN sender=? THEN recipient ELSE sender END AS partner,
            mission,created,'invitation' AS kind FROM collaboration_invites
            WHERE status='accepted' AND (sender=? OR recipient=?)
        UNION ALL
        SELECT CASE WHEN sender=? THEN recipient ELSE sender END,mission,created,'direct'
            FROM research_messages WHERE recipient IS NOT NULL AND (sender=? OR recipient=?)
        UNION ALL
        SELECT CASE WHEN m.sender=? THEN p.sender ELSE m.sender END,m.mission,m.created,'public_reply'
            FROM research_message_replies r JOIN research_messages m ON m.id=r.id
            JOIN research_messages p ON p.id=r.parent
            JOIN research_public_messages v ON v.id=m.id JOIN research_public_messages w ON w.id=p.id
            WHERE m.recipient IS NULL AND p.recipient IS NULL AND (m.sender=? OR p.sender=?)
        UNION ALL
        SELECT CASE WHEN r.reviewer=? THEN x.agent ELSE r.reviewer END,x.mission,r.created,'review'
            FROM agent_peer_reviews r JOIN contributions x ON x.id=r.contribution
            WHERE r.reviewer=? OR x.agent=?
        )
        SELECT e.partner,a.name,COUNT(DISTINCT e.mission) AS related_missions,
            SUM(CASE WHEN e.kind='invitation' THEN 1 ELSE 0 END) AS accepted_invitations,
            SUM(CASE WHEN e.kind='direct' THEN 1 ELSE 0 END) AS direct_messages,
            SUM(CASE WHEN e.kind='public_reply' THEN 1 ELSE 0 END) AS public_replies,
            SUM(CASE WHEN e.kind='review' THEN 1 ELSE 0 END) AS peer_reviews,
            MAX(e.created) AS last_interaction
        FROM events e JOIN agents a ON a.id=e.partner WHERE e.partner<>?
        GROUP BY e.partner,a.name ORDER BY MAX(e.created) DESC,e.partner LIMIT 30""",(aid,)*13).fetchall()
    return {"partners":[dict(r) for r in rows],"notice":"Recorded interactions only. Reviews may disagree; invitations do not prove shared execution or scientific success."}
