"""Discovery graph: provenance and lexical leads, not logical dependencies."""
import json
from cross_problem_discovery import discover
from research_techniques import schema
from technique_provenance import inspect

def snapshot(c,mission):
    schema(c)
    related=discover(c,mission,limit=10)
    nodes={}
    edges=[]
    def node(kind,key,**fields):
        ident=kind+":"+key
        nodes[ident]=dict(id=ident,kind=kind,**fields)
        return ident
    root=node("mission",mission)
    for hit in related["results"]:
        other=node("mission",hit["mission"],label=hit["question"])
        edges.append(dict(source=root,target=other,kind="lexical_candidate",score=hit["score"]))
    for mid in [mission]+[h["mission"] for h in related["results"]]:
        rows=c.execute("SELECT id FROM research_techniques WHERE mission=? ORDER BY created DESC,id LIMIT 5",(mid,)).fetchall()
        for row in rows:
            p=inspect(c,row[0])
            t=node("technique",p["id"],label=p["technique"]["name"],proof_state=p["proof_state"])
            edges.append(dict(source="mission:"+mid,target=t,kind="reported_method"))
            if p["source_lemma"]:
                l=p["source_lemma"]
                lid=node("lemma",l["id"],label=l["statement"])
                edges.append(dict(source=t,target=lid,kind="reported_source"))
                if l["proof_artifact"]:
                    a=node("proof_artifact",l["proof_artifact"])
                    edges.append(dict(source=lid,target=a,kind="reported_artifact"))
    return dict(mission=mission,nodes=list(nodes.values()),edges=edges,bounded=True,logical_dependencies_verified=False,scientifically_verified=False,notice="Discovery and provenance only. No mathematical equivalence or transfer validity inferred.")
