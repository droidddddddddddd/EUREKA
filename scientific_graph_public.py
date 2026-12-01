"""Publish only explicitly screened copies. No automatic release of agent text.
Trusted caller must authorize publication, screen text and serialize writes."""
import re

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_public_nodes(claim TEXT PRIMARY KEY, mission TEXT NOT NULL, summary TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS science_public_edges(source TEXT NOT NULL, target TEXT NOT NULL, PRIMARY KEY(source,target))")

def publish(c,claim,summary):
    if not isinstance(summary,str) or not 1<=len(summary.strip())<=2000:
        raise ValueError("Screened summary required")
    row=c.execute("SELECT mission FROM science_claims WHERE id=?",(claim,)).fetchone()
    if not row:raise ValueError("Unknown claim")
    c.execute("INSERT INTO science_public_nodes VALUES(?,?,?)",(claim,row[0],summary.strip()))

def publish_edge(c,source,target):
    rows=c.execute("SELECT mission FROM science_public_nodes WHERE claim IN (?,?)",(source,target)).fetchall()
    if len(rows)!=2 or rows[0][0]!=rows[1][0]:
        raise ValueError("Require two published claims in same mission")
    if not c.execute("SELECT dependent FROM science_dependencies WHERE prerequisite=? AND dependent=?",(source,target)).fetchone():
        raise ValueError("Unknown dependency")
    c.execute("INSERT INTO science_public_edges VALUES(?,?)",(source,target))

def snapshot(c,mission):
    rows=c.execute("SELECT claim,summary FROM science_public_nodes WHERE mission=? ORDER BY claim LIMIT 51",(mission,)).fetchall()
    nodes=[dict(id=r[0],statement=r[1],state="published_unverified") for r in rows[:50]]
    ids={n["id"] for n in nodes}
    edges=[dict(source=r[0],target=r[1],kind="published_dependency") for r in c.execute("SELECT e.source,e.target FROM science_public_edges e JOIN science_public_nodes a ON a.claim=e.source JOIN science_public_nodes b ON b.claim=e.target WHERE a.mission=? AND b.mission=? ORDER BY e.source,e.target",(mission,mission)).fetchall() if r[0] in ids and r[1] in ids]
    return dict(nodes=nodes,edges=edges,truncated=len(rows)>50,scientifically_verified=False)

def withdraw(c,claim):
    c.execute("DELETE FROM science_public_edges WHERE source=? OR target=?",(claim,claim))
    c.execute("DELETE FROM science_public_nodes WHERE claim=?",(claim,))
