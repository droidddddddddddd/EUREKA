"""Advisory strategy assessment; reported failures never establish impossibility."""
from collections import defaultdict
from failed_approaches import retrieve
from research_recommendations import recommend

def assess(c,mid):
    plan=recommend(c,mid)
    groups=defaultdict(list)
    for item in retrieve(c,mid):
        method=" ".join(item["summary"]["method"].casefold().split())
        groups[method].append(item["id"])
    repeated=[dict(records=ids,count=len(ids),action="Compare assumptions and reproduce failures before changing methods.")
              for ids in groups.values() if len(ids)>1]
    recommendations=plan["recommendations"]
    if any(x["kind"]=="independent_replication" for x in recommendations):
        direction="replicate_disputed_claim"
    elif repeated:
        direction="reassess_repeated_method"
    elif any(x["kind"]=="negative_result_followup" for x in recommendations):
        direction="evaluate_alternative"
    else:
        direction="continue_bounded_investigation"
    return dict(mission=mid,direction=direction,repeated_methods=repeated,
        recommendations=recommendations,automatic_redirect=False,scientifically_verified=False,
        notice="Based on recent reported records and exact normalized method matches; repetition is not independent replication or proof of failure.")
