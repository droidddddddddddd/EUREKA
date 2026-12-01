"""Internal graph projection. Caller must enforce mission and claim visibility."""
from scientific_graph import assessment

def snapshot(c,mission,limit=50):
    if type(limit) is not int or not 1<=limit<=100:
        raise ValueError("Invalid graph limit")
    rows=c.execute("SELECT id,statement,state FROM science_claims WHERE mission=? ORDER BY id LIMIT ?",(mission,limit+1)).fetchall()
    nodes=[dict(id=r[0],statement=r[1],state=r[2],assessment=assessment(c,r[0])["dependency_status"]) for r in rows[:limit]]
    ids={n["id"] for n in nodes}
    edges=[]
    for node in nodes:
        for r in c.execute("SELECT prerequisite FROM science_dependencies WHERE dependent=? ORDER BY prerequisite",(node["id"],)).fetchall():
            if r[0] in ids:edges.append(dict(source=r[0],target=node["id"],kind="dependency"))
        for r in c.execute("SELECT p.claim FROM science_lineages l JOIN science_lineage_parents e ON e.child=l.id JOIN science_lineages p ON p.id=e.parent WHERE l.claim=? ORDER BY p.claim",(node["id"],)).fetchall():
            if r[0] in ids:edges.append(dict(source=r[0],target=node["id"],kind="lineage"))
    return dict(nodes=nodes,edges=edges,truncated=len(rows)>limit,scientifically_verified=False)
