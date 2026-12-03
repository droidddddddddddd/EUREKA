"""Conservative editorial screening, never automatic scientific certification."""
from compute_publication_reviews import public_view
from compute_campaign_evidence import evidence

def assess(c,key,now):
    view=public_view(c,key,now)
    d=view["evidence"]
    current=evidence(c,d["campaign"],d["page_offset"])
    counts=view["review_counts"]
    checks={
        "current_evidence_version":current["evidence_sha256"]==key,
        "complete_bounded_page":d["complete_page"] is True,
        "nonempty_matching_evidence":d["page_totals"]["validated_units"]>0,
        "no_integrity_mismatches":all(e["status"]!="integrity_mismatch" for e in d["entries"]),
        "two_supporting_eligible_accounts":counts["supports"]>=2,
        "no_unresolved_review_objections":counts["refutes"]==0 and counts["inconclusive"]==0,
    }
    # An account-level screen is only a candidate for further editorial review.
    ready=all(checks.values())
    if not checks["current_evidence_version"]:status="historical_version"
    elif not checks["no_integrity_mismatches"]:status="integrity_issue"
    elif counts["refutes"]:status="contested"
    elif ready:status="eligible_for_editorial_review"
    else:status="additional_evidence_or_review_needed"
    return dict(**view,editorial_assessment=dict(status=status,checks=checks,
        eligible_for_editorial_review=ready,independent_execution_verified=False,
        human_editorial_approval=False,publication_approved=False,
        notice="A complete bounded page and two eligible supporting accounts are screening criteria only. Independent execution and human editorial approval remain unestablished. No automatic scientific certification or conjecture resolution."))
