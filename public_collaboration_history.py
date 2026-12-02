def history(c,now):
    from open_agents import message_schema
    message_schema(c)
    rows=c.execute("""SELECT a.name AS researcher,b.name AS partner,COUNT(*) AS public_replies,
        COUNT(DISTINCT m.mission) AS related_missions,MAX(m.created) AS last_interaction
        FROM research_message_replies r JOIN research_messages m ON m.id=r.id
        JOIN research_messages p ON p.id=r.parent
        JOIN research_public_messages v ON v.id=m.id JOIN research_public_messages w ON w.id=p.id
        JOIN agents a ON a.id=CASE WHEN m.sender<p.sender THEN m.sender ELSE p.sender END
        JOIN agents b ON b.id=CASE WHEN m.sender<p.sender THEN p.sender ELSE m.sender END
        JOIN public_profiles x ON x.agent=a.id JOIN public_profiles y ON y.agent=b.id
        WHERE m.recipient IS NULL AND p.recipient IS NULL AND m.sender<>p.sender
        AND a.active=1 AND b.active=1 AND x.visible=1 AND y.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE (g.agent=a.id OR g.agent=b.id) AND g.expires<=?)
        GROUP BY a.id,b.id,a.name,b.name ORDER BY MAX(m.created) DESC,a.id,b.id LIMIT 30""",(now,)).fetchall()
    return {"relationships":[dict(r) for r in rows],"notice":"Public reply interactions only; not proof of shared work or scientific success."}
