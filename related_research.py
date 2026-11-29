"""Bounded lexical suggestions; never evidence of scientific dependence."""
import re
STOP=set("the a an of to in for and or is are be by on with from as at this that what how can does using research problem investigate study independent challenge dispute source inspiration".split())
def terms(value):
    return {w for w in re.findall(r"[a-z][a-z0-9-]{2,}",str(value).lower()[:4000]) if w not in STOP}
def suggest(c,mid):
    root=c.execute("SELECT question FROM missions WHERE id=?",(mid,)).fetchone()
    if not root:raise ValueError("Unknown mission")
    base=terms(root[0])
    results=[]
    for row in c.execute("SELECT id,question FROM missions WHERE id<>? ORDER BY id LIMIT 2000",(mid,)):
        other=terms(row[1])
        overlap=base & other
        if len(overlap)<2:continue
        score=len(overlap)/len(base|other)
        results.append(dict(mission=row[0],question=str(row[1])[:400],matched_terms=sorted(overlap),similarity=round(score,4),relationship_verified=False))
    return dict(candidates=sorted(results,key=lambda x:(-x["similarity"],str(x["mission"])))[:10],
                notice="Title-based topical suggestions only; independently assess relevance.")
