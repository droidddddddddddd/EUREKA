"""Operator-only scientific communication history; never query credentials."""
def recent(c):
    from open_agents import message_schema
    message_schema(c)
    rows=c.execute("""SELECT m.id,m.sender,s.name AS sender_name,m.recipient,
        t.name AS recipient_name,m.mission,m.body,m.created,r.parent AS reply_to,
        CASE WHEN p.id IS NULL THEN 0 ELSE 1 END AS public
        FROM research_messages m LEFT JOIN agents s ON s.id=m.sender
        LEFT JOIN agents t ON t.id=m.recipient
        LEFT JOIN research_message_replies r ON r.id=m.id
        LEFT JOIN research_public_messages p ON p.id=m.id
        ORDER BY m.created DESC,m.id DESC LIMIT 100""").fetchall()
    return [dict(row) for row in rows]
