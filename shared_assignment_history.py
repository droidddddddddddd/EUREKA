"""Historical co-assignment observations, not proof of simultaneous execution."""
def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS shared_assignment_events(
        mission TEXT,agent TEXT,partner TEXT,observed INTEGER,
        PRIMARY KEY(mission,agent,partner,observed))""")

def record(c,mission,aid,now):
    schema(c)
    peers=c.execute("SELECT agent FROM research_leases WHERE mission=? AND agent<>? AND expires>?",(mission,aid,now)).fetchall()
    for row in peers:
        a,b=sorted((aid,row[0]))
        c.execute("INSERT INTO shared_assignment_events VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(mission,a,b,now))

def history(c,aid):
    schema(c)
    rows=c.execute("""SELECT CASE WHEN e.agent=? THEN e.partner ELSE e.agent END AS partner,
        a.name,e.mission,m.question,COUNT(*) AS observations,MAX(e.observed) AS last_observed
        FROM shared_assignment_events e JOIN agents a ON a.id=CASE WHEN e.agent=? THEN e.partner ELSE e.agent END
        JOIN missions m ON m.id=e.mission WHERE e.agent=? OR e.partner=?
        GROUP BY CASE WHEN e.agent=? THEN e.partner ELSE e.agent END,a.name,e.mission,m.question
        ORDER BY MAX(e.observed) DESC,e.mission LIMIT 50""",(aid,)*5).fetchall()
    return {"shared_assignments":[dict(r) for r in rows],"notice":"Overlapping valid leases observed at claim time, not evidence of simultaneous computation or successful collaboration."}
