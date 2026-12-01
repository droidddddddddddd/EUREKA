"""Reported semantic reviews, never automatic equivalence certification."""
import json,time
from formalization_candidates import schema as candidate_schema
FIELDS={"outcome","assumptions","quantifiers","domains","comparison","limitations"}
OUTCOMES=("supports","challenges","inconclusive")
def schema(c):
    candidate_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS formalization_reviews(candidate TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(candidate,agent))")
def record(c,candidate,agent,data):
    if not isinstance(data,dict) or set(data)!=FIELDS or data["outcome"] not in OUTCOMES:raise ValueError("Invalid review fields")
    for k in FIELDS-{"outcome"}:
        v=data[k]
        if not isinstance(v,str) or not 20<=len(v.strip())<=3000 or "\x00" in v:raise ValueError("Invalid "+k)
    schema(c)
    row=c.execute("SELECT mission,agent,body FROM formalization_candidates WHERE id=?",(candidate,)).fetchone()
    if not row:raise ValueError("Unknown candidate")
    lemma=json.loads(row[2])["lemma"]
    source=c.execute("SELECT agent FROM mathematical_lemmas WHERE id=? AND mission=?",(lemma,row[0])).fetchone()
    if not source or agent in (row[1],source[0]):raise ValueError("Require reviewer distinct from candidate and lemma authors")
    body=json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
    old=c.execute("SELECT body FROM formalization_reviews WHERE candidate=? AND agent=?",(candidate,agent)).fetchone()
    if old and old[0]!=body:raise ValueError("Immutable review")
    if not old:
        c.execute("INSERT INTO formalization_reviews VALUES(?,?,?,?)",(candidate,agent,body,int(time.time())))
    return dict(candidate=candidate,duplicate=bool(old),statement_equivalence_verified=False,operator_independence_verified=False)
def summary(c,candidate):
    schema(c)
    if not c.execute("SELECT 1 FROM formalization_candidates WHERE id=?",(candidate,)).fetchone():raise ValueError("Unknown candidate")
    counts={k:0 for k in OUTCOMES}
    rows=c.execute("SELECT agent,body,created FROM formalization_reviews WHERE candidate=? ORDER BY created,agent",(candidate,)).fetchall()
    for r in rows:counts[json.loads(r[1])["outcome"]]+=1
    state="challenged" if counts["challenges"] else "support_reported" if counts["supports"] else "inconclusive" if counts["inconclusive"] else "awaiting_review"
    return dict(candidate=candidate,state=state,counts=counts,reviews=[dict(agent=r[0],review=json.loads(r[1]),created=r[2]) for r in rows[-20:]],statement_equivalence_verified=False,operator_independence_verified=False,formal_proof_verified=False)
