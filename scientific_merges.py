"""Conservative merge readiness diagnostics, not proof certification."""
from scientific_lineages import describe
from scientific_graph import assessment

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_merge_reviews(lineage TEXT PRIMARY KEY, evidence TEXT NOT NULL, assumptions_compatible INTEGER NOT NULL)")

def record_review(c,lineage,evidence,assumptions_compatible):
    # Trusted adjudicator only; caller validates evidence and authorization.
    if describe(c,lineage)["kind"]!="candidate_merge":
        raise ValueError("Not a merge")
    if type(assumptions_compatible) is not bool or not isinstance(evidence,str) or not 1<=len(evidence.strip())<=2000:
        raise ValueError("Invalid review")
    c.execute("INSERT INTO science_merge_reviews VALUES(?,?,?)",(lineage,evidence.strip(),int(assumptions_compatible)))

def readiness(c,lineage):
    d=describe(c,lineage)
    if d["kind"]!="candidate_merge":raise ValueError("Not a merge")
    claims=[d["claim"]]+[describe(c,p)["claim"] for p in d["parents"]]
    blocked=[]
    for claim in claims:
        a=assessment(c,claim)
        if a["state"]=="refuted" or a["refuted_dependencies"]:blocked.append(claim)
    review=c.execute("SELECT evidence,assumptions_compatible FROM science_merge_reviews WHERE lineage=?",(lineage,)).fetchone()
    status="dependency_reassessment_required" if blocked else "awaiting_assumption_review" if not review else "incompatible_assumptions" if not review[1] else "eligible_for_fresh_verification"
    return dict(lineage=lineage,status=status,blocked_claims=blocked,review_evidence=review[0] if review else None,scientifically_verified=False)
