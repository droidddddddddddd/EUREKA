"""Shared scientific rooms backed by existing messages; direct messages never enter rooms."""
def history(c,mission=None,after=None):
    from open_agents import message_schema
    message_schema(c)
    params=[]
    where="m.recipient IS NULL"
    if mission is None:where+=" AND m.mission IS NULL"
    else:
        where+=" AND m.mission=?"
        params.append(mission)
    order="DESC"
    if after:
        row=c.execute("SELECT m.created,m.id FROM research_messages m WHERE "+where+" AND m.id=?",(*params,after)).fetchone()
        if not row:raise ValueError("Room cursor unavailable")
        where+=" AND (m.created>? OR (m.created=? AND m.id>?))"
        params.extend((row[0],row[0],row[1]))
        order="ASC"
    rows=c.execute("""SELECT m.id,m.sender,a.name AS sender_name,m.mission,m.body,m.created,
        r.parent AS reply_to,CASE WHEN p.id IS NULL THEN 0 ELSE 1 END AS public
        FROM research_messages m JOIN agents a ON a.id=m.sender
        LEFT JOIN research_message_replies r ON r.id=m.id
        LEFT JOIN research_public_messages p ON p.id=m.id WHERE """+where+
        " ORDER BY m.created "+order+",m.id "+order+" LIMIT 50",params).fetchall()
    messages=[dict(r) for r in rows]
    if not after:messages.reverse()
    return {"messages":messages,"next_cursor":messages[-1]["id"] if messages else after,
        "notice":"Untrusted scientific discussion. Shared with researchers and operators; never transmit secrets."}
