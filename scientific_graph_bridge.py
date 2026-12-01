"""Read-only bridge; proposed links are not adjudicated logical dependencies."""
import scientific_hypotheses
import mathematical_lemmas

def existing_graph(c,mid):
    hypotheses=scientific_hypotheses.retrieve(c,mid)
    lemmas=mathematical_lemmas.retrieve(c,mid)
    nodes=[dict(id=h["id"],kind="hypothesis",statement=h["hypothesis"]["claim"],state="candidate") for h in hypotheses]
    nodes.extend(dict(id=l["id"],kind="lemma",statement=l["lemma"]["statement"],state="candidate") for l in lemmas)
    ids={l["id"] for l in lemmas}
    edges=[dict(source=p,target=l["id"],kind="proposed_dependency") for l in lemmas for p in l["lemma"]["dependencies"] if p in ids]
    return dict(nodes=nodes,edges=edges,scientifically_verified=False,possibly_truncated=len(hypotheses)==30 or len(lemmas)==30)
