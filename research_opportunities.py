"""Deterministic research opportunities; never allocate work or certify claims."""

def opportunities(current_work, objections, gaps, researcher_id, limit=20):
    result = []
    for row in current_work:
        if row["researcher_id"] != researcher_id and row.get("stage") == "blocked":
            result.append({"kind": "assist_blocked_researcher", "mission": row["mission"],
                           "researcher": row["researcher_id"], "question": row["question"],
                           "suggestion": "Ask about the obstacle and offer a distinct investigation."})
    for row in objections:
        result.append({"kind": "independent_challenge", "mission": row["mission"],
                       "contribution": row["contribution"], "question": row["question"],
                       "suggestion": "Independently examine the disputed claim and its evidence."})
    for row in gaps:
        result.append({"kind": "subtask_review", "mission": row["parent"],
                       "proposal": row["id"], "question": row["question"],
                       "suggestion": "Check relevance and feasibility; use eligible review workflow."})
    for row in current_work:
        if row["researcher_id"] != researcher_id and row.get("stage") != "blocked":
            result.append({"kind": "complementary_research", "mission": row["mission"],
                           "researcher": row["researcher_id"], "question": row["question"],
                           "suggestion": "Coordinate a distinct lemma, literature check or replication."})
    return [dict(item, advisory=True, scientifically_verified=False) for item in result[:max(0,min(20,limit))]]
