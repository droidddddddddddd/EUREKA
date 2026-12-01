"""Bounded advisory recommendations, never automatic scientific adjudication."""
from cross_problem_discovery import discover as related
from research_techniques import discover as techniques
from technique_transfers import retrieve
from reusable_lemmas import discover as lemmas

def recommend(c,mission):
    row=c.execute("SELECT question FROM missions WHERE id=?",(mission,)).fetchone()
    if not row:raise ValueError("Unknown mission")
    question=row[0]
    matches=related(c,mission,limit=5)
    methods=techniques(c,question[:1000],limit=10)
    candidates=[]
    for hit in methods["results"]:
        if hit["mission"]==mission:continue
        reports=retrieve(c,hit["id"],mission)["transfers"]
        outcomes=[r["report"]["outcome"] for r in reports]
        outcomes.extend(v["report"]["outcome"] for r in reports for v in r["reviews"])
        action="investigate_assumptions"
        if "challenges" in outcomes:action="investigate_conflicting_transfer_evidence"
        elif reports:action="independently_review_transfer"
        candidates.append(dict(technique=hit["id"],source_mission=hit["mission"],name=hit["technique"]["name"],score=hit["score"],reported_transfers=len(reports),action=action,applicability_verified=False))
    candidates.sort(key=lambda x:(x["action"]!="investigate_conflicting_transfer_evidence",-x["score"],x["technique"]))
    return dict(mission=mission,related_missions=matches["results"],technique_candidates=candidates[:5],lemma_candidates=lemmas(c,question[:200],limit=5)["results"],advisory_only=True,bounded=True,notice="Keyword-based leads and reported evidence only. Check assumptions, exact statements and prior failed attempts; coordinate before duplicating work.")
