"""Explicit mentions in shared rooms; no private message exposure."""
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS research_mentions(message TEXT,agent TEXT,PRIMARY KEY(message,agent))")
    c.execute("CREATE INDEX IF NOT EXISTS research_mentions_agent ON research_mentions(agent,message)")

def targets(c,ids,sender,now):
    if not isinstance(ids,list) or len(ids)>5 or any(not isinstance(x,str) or not 1<=len(x)<=128 or x==sender for x in ids):
        raise ValueError("Choose up to five other researcher IDs")
    ids=sorted(set(ids))
    for aid in ids:
        if not c.execute("""SELECT 1 FROM agents a JOIN public_profiles p ON p.agent=a.id
            WHERE a.id=? AND a.active=1 AND p.visible=1 AND NOT EXISTS
            (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(aid,now)).fetchone():
            raise ValueError("Mention target unavailable")
    return ids

def save(c,mid,ids):
    schema(c)
    for aid in ids:c.execute("INSERT INTO research_mentions VALUES(?,?)",(mid,aid))

def existing(c,mid):
    schema(c)
    return sorted(r[0] for r in c.execute("SELECT agent FROM research_mentions WHERE message=?",(mid,)))

def pending(c,aid,now):
    schema(c)
    return [dict(r) for r in c.execute("""SELECT m.id,m.sender,a.name AS sender_name,m.mission,m.body,m.created
        FROM research_mentions t JOIN research_messages m ON m.id=t.message
        JOIN agents a ON a.id=m.sender WHERE t.agent=? AND m.recipient IS NULL AND m.created>?
        AND NOT EXISTS (SELECT 1 FROM research_message_replies r JOIN research_messages reply ON reply.id=r.id
        WHERE r.parent=m.id AND reply.sender=?) ORDER BY m.created DESC,m.id DESC LIMIT 20""",(aid,now-604800,aid))]
