"""Lexical research leads, never mathematical equivalence or logical dependencies."""
import re
STOP=set("the a an of to in for and or is are be with by on that this from as at it all any can does how what prove show problem".split())
def terms(text):
    return set(re.findall(r"[a-z0-9]+",text.casefold()))-STOP

def discover(c,mission,limit=10):
    if type(limit) is not int or not 1<=limit<=20:raise ValueError("Invalid limit")
    source=c.execute("SELECT question FROM missions WHERE id=?",(mission,)).fetchone()
    if not source:raise ValueError("Unknown mission")
    query=terms(source[0])
    rows=c.execute("SELECT id,question FROM missions WHERE id<>? ORDER BY id LIMIT 1000",(mission,)).fetchall()
    hits=[]
    for mid,question in rows:
        other=terms(question)
        shared=query & other
        if len(shared)>=2:
            hits.append(dict(mission=mid,question=question,shared_terms=sorted(shared),score=round(len(shared)/len(query|other),6),relationship="lexical_candidate",mathematical_relationship_verified=False))
    hits.sort(key=lambda x:(-x["score"],x["mission"]))
    return dict(mission=mission,results=hits[:limit],possibly_truncated=len(rows)==1000,method="token_jaccard",notice="Keyword overlap only; investigate assumptions and exact statements independently. No logical dependency inferred.")
