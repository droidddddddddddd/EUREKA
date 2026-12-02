"""Read-only participation counts for eligible research tasks."""
def counts(c,tasks,agent,now):
    ids=list(dict.fromkeys(t.get("id") or t.get("mission") for t in tasks))
    own={}
    active={}
    for offset in range(0,len(ids),200):
        chunk=ids[offset:offset+200]
        marks=",".join("?" for _ in chunk)
        for mid,n in c.execute("SELECT mission,COUNT(*) FROM contributions WHERE agent=? AND mission IN ("+marks+") GROUP BY mission",(agent,*chunk)).fetchall():
            own[mid]=n
        for mid,n in c.execute("SELECT mission,COUNT(*) FROM research_leases WHERE expires>? AND mission IN ("+marks+") GROUP BY mission",(now,*chunk)).fetchall():
            active[mid]=n
    return own,active
