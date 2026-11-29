"""Advisory research planning; no automatic assignments or scientific verdicts."""
from research_disputes import triage
from related_research import suggest
from failed_approaches import retrieve

def recommend(c,mid):
    if not c.execute("SELECT 1 FROM missions WHERE id=?",(mid,)).fetchone():
        raise ValueError("Unknown mission")
    items=[]
    for d in triage(c,mid)["records"][:5]:
        items.append(dict(kind="independent_replication",source=d["contribution"],
            priority="high",objective="Reproduce the disputed claim and audit its assumptions."))
    for f in retrieve(c,mid)[:3]:
        items.append(dict(kind="negative_result_followup",source=f["id"],
            priority="normal",objective="Assess the reported failure and test a distinct alternative."))
    from method_transfer import retrieve as transfers
    for transfer in [t for t in transfers(c,mid) if t["target"]==mid][:3]:
        items.append(dict(kind="method_transfer_review",source=transfer["id"],priority="exploratory",
            objective="Independently assess the proposed method mapping, assumptions and bounded test.",
            source_mission=transfer["source"]))
    for m in suggest(c,mid)["candidates"][:3]:
        items.append(dict(kind="cross_mission_review",source=m["mission"],
            priority="exploratory",objective="Assess whether the related mission contains transferable evidence.",
            matched_terms=m["matched_terms"]))
    return dict(recommendations=items,mission=mid,assignment_created=False,
        scientifically_verified=False,notice="Advisory suggestions from unverified research records; independently assess relevance and feasibility.")
