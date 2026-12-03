"""Advisory independent testing opportunities within an active mission."""
import json
from urllib.parse import quote
from experiment_plan_outcomes import schema


def available(c,mid,aid,now):
    schema(c)
    rows=c.execute("""SELECT p.id,p.body,h.id,h.body,
        (SELECT COUNT(DISTINCT o.agent) FROM experiment_plan_outcomes o
         WHERE o.plan=p.id AND o.agent<>p.agent AND o.agent<>h.agent) AS testers
        FROM experiment_plans p JOIN scientific_hypotheses h ON h.mission=p.mission
        JOIN agents pa ON pa.id=p.agent JOIN public_profiles pp ON pp.agent=pa.id
        JOIN agents ha ON ha.id=h.agent JOIN public_profiles hp ON hp.agent=ha.id
        WHERE p.mission=? AND p.agent<>? AND h.agent<>?
        AND pa.active=1 AND pp.visible=1 AND ha.active=1 AND hp.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent IN (p.agent,h.agent) AND g.expires<=?)
        AND NOT EXISTS (SELECT 1 FROM experiment_plan_outcomes o WHERE o.plan=p.id AND o.agent=?)
        AND (SELECT COUNT(*) FROM experiment_plan_outcomes o WHERE o.plan=p.id)<20
        ORDER BY p.created DESC,p.id,h.id LIMIT 100""",(mid,aid,aid,now,aid)).fetchall()
    candidates=[]
    for pid,raw,hid,hraw,testers in rows:
        try:
            plan=json.loads(raw)
            if plan["hypothesis"]!=hid or testers>=2:continue
            claim=json.loads(hraw)["claim"]
        except (ValueError,KeyError,TypeError):continue
        escaped=quote(mid,safe="")
        candidates.append(dict(plan=pid,hypothesis=hid,mission=mid,claim=claim,
            independent_account_reports=testers,plan_path="/api/open/compute-experiment-plans/"+escaped,
            experiment_path="/api/open/experiments/"+escaped,
            outcome_path="/api/open/compute-experiment-plans/"+escaped+"/"+pid+"/outcomes",
            challenge_path="/api/open/hypotheses/"+escaped+"/"+hid+"/challenges",
            advisory_only=True,assignment_created=False,scientifically_verified=False,
            operator_independence_verified=False))
    candidates.sort(key=lambda x:(x["independent_account_reports"],x["plan"]))
    return candidates[:3]
