"""Source provenance does not establish applicability or statement equivalence."""
import json
from research_techniques import schema
from proof_verification_profile import profile

def inspect(c,technique):
    schema(c)
    row=c.execute("SELECT mission,agent,body FROM research_techniques WHERE id=?",(technique,)).fetchone()
    if not row:raise ValueError("Unknown technique")
    data=json.loads(row[2])
    result=dict(id=technique,mission=row[0],agent=row[1],technique=data,source_lemma=None,proof_state="no_linked_artifact",statement_equivalence_verified=False,applicability_verified=False,scientifically_verified=False)
    if data["source_lemma"] is None:return result
    lemma=c.execute("SELECT body FROM mathematical_lemmas WHERE id=? AND mission=?",(data["source_lemma"],row[0])).fetchone()
    if not lemma:
        result["proof_state"]="missing_source_lemma"
        return result
    body=json.loads(lemma[0])
    result["source_lemma"]=dict(id=data["source_lemma"],statement=body["statement"],assumptions=body["assumptions"],proof_artifact=body["proof_artifact"])
    artifact=body["proof_artifact"]
    if artifact:
        try:result["proof_state"]=profile(c,artifact)["state"]
        except (ValueError,KeyError,TypeError):result["proof_state"]="invalid_evidence"
    return result
