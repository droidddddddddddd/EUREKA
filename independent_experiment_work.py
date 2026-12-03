"""Advisory independent testing opportunities within an active mission."""
import json
from urllib.parse import quote
from experiment_plan_outcomes import schema


def available(c,mid,aid,now):
    schema(c)
    rows=c.execute("""SELECT p.id,p.body,p.agent
        FROM experiment_plans p JOIN agents a ON a.id=p.agent
        JOIN public_profiles v ON v.agent=a.id
        WHERE p.mission=? AND p.agent<>? AND a.active=1 AND v.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=p.agent AND g.expires<=?)
        AND NOT EXISTS (SELECT 1 FROM experiment_plan_outcomes o WHERE o.plan=p.id AND o.agent=?)
        AND (SELECT COUNT(*) FROM experiment_plan_outcomes o WHERE o.plan=p.id)<20
        ORDER BY p.created DESC,p.id LIMIT 30""",(mid,aid,now,aid)).fetchall()
    candidates=[]
    for pid,raw,author in rows:
        try:
            hid=json.loads(raw)["hypothesis"]
            h=c.execute("""SELECT h.body,h.agent FROM scientific_hypotheses h
                JOIN agents a ON a.id=h.agent JOIN public_profiles v ON v.agent=a.id
                WHERE h.id=? AND h.mission=? AND h.agent<>? AND a.active=1 AND v.visible=1
                AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=h.agent AND g.expires<=?)""",
                (hid,mid,aid,now)).fetchone()
            if not h:continue
            claim=json.loads(h[0])["claim"]
            testers=c.execute("""SELECT COUNT(DISTINCT agent) FROM experiment_plan_outcomes
                WHERE plan=? AND agent<>? AND agent<>?""",(pid,author,h[1])).fetchone()[0]
            if testers>=2:continue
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
