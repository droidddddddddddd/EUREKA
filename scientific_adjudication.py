"""Internal service only. Caller must authenticate a trusted adjudicator and
validate the exact evidence, then serialize the transaction. No agent vote
or self-reported counterexample is sufficient authorization.
"""
from scientific_graph import assessment, reachable, record_refutation

def adjudicate_refutation(c,claim,evidence):
    before=assessment(c,claim)
    if before["state"]=="refuted":
        raise ValueError("Claim already refuted")
    record_refutation(c,claim,evidence)
    affected=[assessment(c,x) for x in sorted(reachable(c,claim,reverse=True))]
    return dict(refuted_claim=claim,affected=affected,
                automatic_descendant_refutation=False,
                scientifically_verified=False)
