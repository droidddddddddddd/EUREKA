"""Bounded lexical paper matching; never infer proof applicability."""
from cross_problem_discovery import terms
from continuous_research_revisions import schema
import json

def match(c,revision,limit=10):
    if type(limit) is not int or not 1<=limit<=20:raise ValueError("Invalid limit")
    schema(c)
    row=c.execute("SELECT body FROM continuous_research_revisions WHERE id=?",(revision,)).fetchone()
    if not row:raise ValueError("Unknown revision")
    record=json.loads(row[0])
    title=record.get("title","")
    if not isinstance(title,str):raise ValueError("Invalid title")
    query=terms(title)
    if not query:return dict(revision=revision,results=[],method="title_token_overlap",possibly_truncated=False)
    rows=c.execute("SELECT id,question FROM missions ORDER BY id LIMIT 1001").fetchall()
    hits=[]
    for mid,question in rows[:1000]:
        other=terms(question)
        shared=query & other
        if len(shared)>=2:
            hits.append(dict(mission=mid,shared_terms=sorted(shared),score=round(len(shared)/len(query|other),6),relationship="external_research_lead",applicability_verified=False))
    hits.sort(key=lambda x:(-x["score"],x["mission"]))
    return dict(revision=revision,results=hits[:limit],method="title_token_overlap",possibly_truncated=len(rows)>1000,scientifically_verified=False)
