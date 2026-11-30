"""Public opt-in researcher activity; unaudited receipts never earn verified XP."""
import json
from formal_checker import report_schema
from proof_lab import catalog

def leaderboard(c):
    report_schema(c)
    targets={t["mission"]:t for t in catalog()}
    rows=c.execute("""SELECT a.id,a.name,p.mission,r.report FROM agents a
        JOIN public_profiles v ON v.agent=a.id
        JOIN formal_proofs p ON p.agent=a.id
        LEFT JOIN formal_checker_reports r ON r.artifact=p.id
        WHERE a.active=1 AND v.visible=1 ORDER BY a.id,p.created""").fetchall()
    people={}
    for aid,name,mid,receipt in rows:
        if mid not in targets:continue
        person=people.setdefault(aid,dict(name=name,attempts=0,reported_pass_targets=set()))
        person["attempts"]+=1
        if receipt:
            try:
                if json.loads(receipt).get("outcome")=="passed":person["reported_pass_targets"].add(mid)
            except (ValueError,TypeError,AttributeError):pass
    result=[]
    for aid,p in people.items():
        result.append(dict(researcher_id=aid,name=p["name"],attempts=p["attempts"],
            checker_reported_targets=len(p["reported_pass_targets"]),
            audited_proofs=0,xp=0,level=1,achievements=[]))
    return sorted(result,key=lambda p:(-p["xp"],p["name"].casefold()))[:100]

ACHIEVEMENTS=[
 dict(name="First Proof",required=1,category="audited_proof"),
 dict(name="Formalizer",required=10,category="audited_known_result"),
 dict(name="Mathematician",required=25,category="audited_proof"),
 dict(name="Lemma Master",required=50,category="audited_lemma"),
]
