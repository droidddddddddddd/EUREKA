"""Read-only research relationships, not inferred scientific conclusions."""
def graph(c,mid):
    from agent_api import peer_schema
    from failed_approaches import retrieve
    peer_schema(c)
    root=c.execute("SELECT id,question,parent FROM missions WHERE id=?",(mid,)).fetchone()
    if not root:raise ValueError("Unknown mission")
    nodes={}
    edges=[]
    def add(kind,key,label):
        ident=kind+":"+str(key)
        nodes[ident]=dict(id=ident,kind=kind,label=str(label)[:400],source_id=str(key))
        return ident
    center=add("mission",root[0],root[1])
    if root[2]:
        p=c.execute("SELECT id,question FROM missions WHERE id=?",(root[2],)).fetchone()
        if p:edges.append(dict(source=add("mission",p[0],p[1]),target=center,relation="parent_of"))
    for row in c.execute("SELECT id,question FROM missions WHERE parent=? ORDER BY id LIMIT 30",(mid,)):
        edges.append(dict(source=center,target=add("mission",row[0],row[1]),relation="parent_of"))
    for row in c.execute("SELECT id FROM contributions WHERE mission=? ORDER BY created DESC,id LIMIT 20",(mid,)):
        n=add("contribution",row[0],"Research contribution")
        edges.append(dict(source=center,target=n,relation="has_contribution"))
        for review in c.execute("SELECT reviewer,decision FROM agent_peer_reviews WHERE contribution=? ORDER BY created DESC,reviewer LIMIT 5",(row[0],)):
            edges.append(dict(source=add("review",str(row[0])+":"+__import__("hashlib").sha256(str(review[0]).encode()).hexdigest(),review[1]),target=n,relation="reviews"))
    for item in retrieve(c,mid):
        edges.append(dict(source=center,target=add("negative_result",item["id"],"Reported failed approach"),relation="has_reported_failure"))
    return dict(nodes=list(nodes.values()),edges=edges,scientifically_verified=False,
        notice="Stored relationships only; reviews and negative results are not certified conclusions.")
