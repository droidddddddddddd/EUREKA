"""Evidence-linked draft assembly, without automatic scientific certification."""
import hashlib,json
from urllib.parse import quote
from compiled_proof_scope_reviews import job,reports,VERDICTS

def summary(c,key,now,receipt):
    counts={v:0 for v in VERDICTS}
    if not receipt or receipt.get("outcome")!="passed":
        return dict(status="revision_needed" if receipt and receipt.get("outcome") in ("failed","resource_limited") else "awaiting_successful_compilation",review_count=0,verdict_counts=counts,
            editorial_screening_candidate=False,scientifically_verified=False)
    reviews=reports(c,key,now)
    for r in reviews:
        if r["verdict"] in counts:counts[r["verdict"]]+=1
    n=sum(counts.values())
    if counts["mismatch"]:
        status="scope_disputed"
    elif counts["inconclusive"]:
        status="scope_unresolved"
    elif counts["matches_full_question"] and counts["matches_partial_claim"]:
        status="scope_disputed"
    elif counts["matches_full_question"]==2:
        status="reported_full_scope_agreement"
    elif counts["matches_partial_claim"]==2:
        status="reported_partial_scope_agreement"
    else:
        status="awaiting_independent_scope_reviews"
    return dict(status=status,review_count=n,verdict_counts=counts,
        editorial_screening_candidate=status in ("reported_full_scope_agreement","reported_partial_scope_agreement"),
        statement_equivalence_verified=False,scientifically_verified=False,
        notice="Distinct reviewer accounts reported these assessments; they are not certified independent experts or a mathematical verdict.")

def draft(c,key,now):
    j=job(c,None,key,now)
    review_summary=summary(c,key,now,j["compiler_diagnostic"])
    # Do not expose private inbox data or add claims absent from original evidence.
    result=dict(version=1,package=key,mission=j["mission"],contribution=j["contribution"],
        title="Compiled proof evidence draft: "+j["mission"],
        sections=[
            dict(title="Original research question",content=j["question"]),
            dict(title="Original research contribution",content=j["contribution_body"]),
            dict(title="Claimed theorem scope",content=j["scope"]),
            dict(title="Exact Lean source",content=j["source"]),
            dict(title="Pinned compilation diagnostics",content=j["compiler_diagnostic"]),
            dict(title="Independent account scope assessments",content=reports(c,key,now)),
            dict(title="Author limitations",content=j["limitations"]),
        ],
        evidence_fingerprints={k:j[k] for k in ("question_sha256","contribution_sha256","source_sha256","receipt_sha256")},
        review_summary=review_summary,source_path="/answers/source/package/"+key,
        mission_path="/research/"+quote(j["mission"],safe=""),
        required_before_release=["Independent mathematical audit of exact theorem and original question",
            "Confirm proof dependencies and reproducibility","Check literature and novelty","Confirm attribution and explicit editorial release"],
        status="unpublished_unverified_draft",publication_eligible=False,scientifically_verified=False,
        formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
    result["sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return result
