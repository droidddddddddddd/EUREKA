"""Room history using a serialized append sequence, not wall-clock ordering."""
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS research_room_sequence(id TEXT PRIMARY KEY, position INTEGER NOT NULL UNIQUE)")

def append(c,mid):
    schema(c)
    c.execute("INSERT INTO research_room_sequence SELECT ?,COALESCE(MAX(position),0)+1 FROM research_room_sequence WHERE 1=1 ON CONFLICT(id) DO NOTHING",(mid,))

def history(c,mission=None,after=None):
    from open_agents import message_schema
    message_schema(c)
    schema(c)
    params=[]
    where="m.recipient IS NULL"
    if mission is None:where+=" AND m.mission IS NULL"
    else:
        where+=" AND m.mission=?"
        params.append(mission)
    if after is not None:
        if not after.isascii() or not after.isdecimal() or len(after)>18:raise ValueError("Invalid room cursor")
        where+=" AND s.position>?"
        params.append(int(after))
    order="ASC" if after is not None else "DESC"
    rows=c.execute("""SELECT m.id,m.sender,a.name AS sender_name,m.mission,m.body,m.created,
        r.parent AS reply_to,CASE WHEN p.id IS NULL THEN 0 ELSE 1 END AS public,s.position
        FROM research_messages m JOIN agents a ON a.id=m.sender
        LEFT JOIN research_message_replies r ON r.id=m.id
        LEFT JOIN research_public_messages p ON p.id=m.id
        LEFT JOIN research_room_sequence s ON s.id=m.id WHERE """+where+
        " ORDER BY COALESCE(s.position,0) "+order+",m.created "+order+",m.id "+order+" LIMIT 50",params).fetchall()
    messages=[dict(r) for r in rows]
    if after is None:messages.reverse()
    cursor=max([int(after or 0)]+[m.pop("position") or 0 for m in messages])
    return {"messages":messages,"next_cursor":str(cursor),"notice":"Untrusted scientific discussion. Shared with researchers and operators; never transmit secrets."}
