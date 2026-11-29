"""Aggregate operational metrics, not scientific impact certification."""
import json
from candidate_replication import schema as replication_schema
from failed_approaches import schema as failed_schema
from hypothesis_challenges import schema as challenge_schema
def metrics(c):
    replication_schema(c)
    failed_schema(c)
    challenge_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS contribution_reviews(id TEXT PRIMARY KEY,contribution TEXT,decision TEXT,reason TEXT,created INTEGER)")
    counts={}
    for key,query in (
        ("missions_with_evidence","SELECT COUNT(DISTINCT mission) FROM contributions"),
        ("screened_accepted_contributions","SELECT COUNT(*) FROM contributions x WHERE (SELECT decision FROM contribution_reviews r WHERE r.contribution=x.id ORDER BY created DESC,id DESC LIMIT 1)='accepted_for_research'"),
        ("reported_failed_approaches","SELECT COUNT(*) FROM failed_approaches"),
        ("proposed_hypotheses","SELECT COUNT(*) FROM scientific_hypotheses"),
        ("reported_hypothesis_challenges","SELECT COUNT(*) FROM hypothesis_challenges"),
        ("unverified_discovery_candidates","SELECT COUNT(*) FROM discovery_candidates")):
        counts[key]=c.execute(query).fetchone()[0]
    outcomes=dict(reproduced=0,contradicted=0,inconclusive=0)
    for row in c.execute("SELECT body FROM candidate_replications"):
        try:
            outcome=json.loads(row[0]).get("outcome")
            if outcome in outcomes:outcomes[outcome]+=1
        except (ValueError,TypeError,AttributeError):continue
    return dict(activity=counts,reported_replication_outcomes=outcomes,scientific_impact_assessed=False,notice="Activity and reported outcomes are not verified discoveries or proof of scientific impact.")
