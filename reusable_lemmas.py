"""Discover candidate lemmas across missions; never certify statement equivalence."""
import json,re
from mathematical_lemmas import schema

def discover(c,query,limit=10):
    if not isinstance(query,str) or not 1<=len(query.strip())<=200 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid query or limit")
    terms=set(re.findall(r"\w+",query.casefold()))
    if not terms:raise ValueError("No searchable terms")
    schema(c)
    rows=c.execute("SELECT id,mission,body FROM mathematical_lemmas ORDER BY created DESC,id LIMIT 500").fetchall()
    hits=[]
    for row in rows:
        body=json.loads(row[2])
        score=len(terms & set(re.findall(r"\w+",body["statement"].casefold())))
        if score:
            hits.append(dict(id=row[0],mission=row[1],statement=body["statement"],assumptions=body["assumptions"],proof_artifact=body["proof_artifact"],score=score))
    hits.sort(key=lambda h:(-h["score"],h["id"]))
    from proof_verification_profile import profile
    for hit in hits[:limit]:
        artifact=hit["proof_artifact"]
        try:
            hit["replay_status"]=profile(c,artifact)["state"] if artifact else "no_linked_artifact"
        except (ValueError,KeyError,TypeError):
            hit["replay_status"]="invalid_evidence"
        hit["statement_equivalence_verified"]=False
        hit["formal_proof_verified"]=False
    return dict(results=hits[:limit],possibly_truncated=len(rows)==500,notice="Candidate lemmas only. Replay of a linked artifact does not establish equivalence to the lemma statement; check assumptions and exact target before reuse.")
