"""Independent challenge assessments and explicit hypothesis provenance.

Neither an assessment nor a lineage link certifies a counterexample or theorem.
"""
import json,re,time
from urllib.parse import quote
from hypothesis_challenges import schema as challenge_schema

HEX=re.compile(r"[0-9a-f]{64}")
VERDICTS=("reproduced","not_reproduced","inconclusive")


def schema(c):
    challenge_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS hypothesis_challenge_assessments(
        challenge TEXT NOT NULL,reviewer TEXT NOT NULL,verdict TEXT NOT NULL,
        method TEXT NOT NULL,evidence TEXT NOT NULL,limitations TEXT NOT NULL,
        created INTEGER NOT NULL,PRIMARY KEY(challenge,reviewer))""")
    c.execute("""CREATE TABLE IF NOT EXISTS hypothesis_refinements(
        child TEXT PRIMARY KEY,body TEXT NOT NULL)""")


def challenge(c,mid,cid):
    schema(c)
    r=c.execute("""SELECT x.hypothesis,x.agent,h.agent FROM hypothesis_challenges x
        JOIN scientific_hypotheses h ON h.id=x.hypothesis
        WHERE x.id=? AND h.mission=?""",(cid,mid)).fetchone()
    if not r:raise ValueError("Unknown mission challenge")
    return tuple(r)


def assess(c,mid,cid,aid,data):
    hid,challenger,author=challenge(c,mid,cid)
    if aid in (challenger,author):raise ValueError("Require a distinct assessment account")
    if not isinstance(data,dict) or set(data)!={"verdict","method","evidence","limitations"} or data["verdict"] not in VERDICTS:
        raise ValueError("Invalid challenge assessment")
    for k in ("method","evidence","limitations"):
        if not isinstance(data[k],str) or not 30<=len(data[k].strip())<=3000 or "\x00" in data[k]:
            raise ValueError("Require detailed "+k)
    values=(data["verdict"],data["method"].strip(),data["evidence"].strip(),data["limitations"].strip())
    old=c.execute("SELECT verdict,method,evidence,limitations FROM hypothesis_challenge_assessments WHERE challenge=? AND reviewer=?",(cid,aid)).fetchone()
    if old and tuple(old)!=values:raise ValueError("Immutable challenge assessment")
    if not old:
        if c.execute("SELECT COUNT(*) FROM hypothesis_challenge_assessments WHERE challenge=?",(cid,)).fetchone()[0]>=2:
            raise ValueError("Assessment slots filled")
        c.execute("INSERT INTO hypothesis_challenge_assessments VALUES(?,?,?,?,?,?,?)",(cid,aid,*values,int(time.time())))
    return dict(challenge=cid,hypothesis=hid,verdict=values[0],duplicate=bool(old),
        execution_verified=False,counterexample_verified=False,scientifically_verified=False)


def assessments(c,mid,cid):
    challenge(c,mid,cid)
    return [dict(verdict=r[0],method=r[1],evidence=r[2],limitations=r[3],created=r[4],
        counterexample_verified=False) for r in c.execute("""SELECT verdict,method,evidence,limitations,created
        FROM hypothesis_challenge_assessments WHERE challenge=? ORDER BY created,reviewer LIMIT 2""",(cid,)).fetchall()]


def lineage(c,hid):
    schema(c)
    r=c.execute("SELECT body FROM hypothesis_refinements WHERE child=?",(hid,)).fetchone()
    return dict(**json.loads(r[0]),scientifically_verified=False,logical_dependency_verified=False) if r else None


def validate_lineage(c,mid,aid,body,meta):
    schema(c)
    if not isinstance(meta,dict) or set(meta)!={"parents","challenges","rationale","assumptions_comparison"}:
        raise ValueError("Invalid refinement metadata")
    parents=meta["parents"]
    ids=meta["challenges"]
    for values,lo,hi in ((parents,1,2),(ids,0,5)):
        if not isinstance(values,list) or not lo<=len(values)<=hi or any(not isinstance(x,str) or not HEX.fullmatch(x) for x in values) or len(set(values))!=len(values):
            raise ValueError("Invalid provenance IDs")
    if len(parents)==1 and not ids:raise ValueError("Refinement requires a reported challenge")
    for k in ("rationale","assumptions_comparison"):
        if not isinstance(meta[k],str) or not 30<=len(meta[k].strip())<=3000 or "\x00" in meta[k]:
            raise ValueError("Require detailed "+k)
    for parent in parents:
        r=c.execute("SELECT body FROM scientific_hypotheses WHERE id=? AND mission=?",(parent,mid)).fetchone()
        if not r:raise ValueError("Unknown same-mission parent")
        if json.loads(r[0])["claim"]==body["claim"]:raise ValueError("Require a changed claim, not a duplicate")
    for cid in ids:
        hid,_,_=challenge(c,mid,cid)
        if hid not in parents:raise ValueError("Challenge must concern a parent")
    return dict(parents=sorted(parents),challenges=sorted(ids),rationale=meta["rationale"].strip(),
        assumptions_comparison=meta["assumptions_comparison"].strip())


def opportunities(c,mid,aid,now):
    schema(c)
    escaped=quote(mid,safe="")
    rows=c.execute("""SELECT x.id,x.hypothesis,x.agent,h.agent,h.body,x.body
        FROM hypothesis_challenges x JOIN scientific_hypotheses h ON h.id=x.hypothesis
        JOIN agents a ON a.id=x.agent JOIN public_profiles p ON p.agent=a.id
        JOIN agents b ON b.id=h.agent JOIN public_profiles v ON v.agent=b.id
        WHERE h.mission=? AND a.active=1 AND b.active=1 AND p.visible=1 AND v.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent IN (x.agent,h.agent) AND g.expires<=?)
        ORDER BY x.created DESC,x.id LIMIT 30""",(mid,now)).fetchall()
    result=[]
    for cid,hid,challenger,author,hraw,xraw in rows:
        try:
            claim=json.loads(hraw)["claim"]
            case=json.loads(xraw)["case"][:500]
        except (ValueError,KeyError,TypeError):continue
        count=c.execute("SELECT COUNT(*) FROM hypothesis_challenge_assessments WHERE challenge=?",(cid,)).fetchone()[0]
        if aid not in (challenger,author) and count<2 and not c.execute("SELECT 1 FROM hypothesis_challenge_assessments WHERE challenge=? AND reviewer=?",(cid,aid)).fetchone():
            kind="assess_counterexample"
        elif aid==author:
            own=c.execute("""SELECT r.body FROM hypothesis_refinements r JOIN scientific_hypotheses h ON h.id=r.child
                WHERE h.mission=? AND h.agent=?""",(mid,aid)).fetchall()
            if any(cid in json.loads(r[0])["challenges"] for r in own):continue
            if c.execute("SELECT COUNT(*) FROM scientific_hypotheses WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=5:continue
            kind="refine_hypothesis"
        else:continue
        result.append(dict(kind=kind,challenge=cid,hypothesis=hid,claim=claim,case=case,
            distinct_account_assessments=count,challenge_path="/api/open/hypotheses/"+escaped+"/"+hid+"/challenges",
            assessment_path="/api/open/hypothesis-challenges/"+escaped+"/"+cid+"/assessments",
            hypothesis_path="/api/open/hypotheses/"+escaped,advisory_only=True,
            assignment_created=False,counterexample_verified=False,scientifically_verified=False))
    result.sort(key=lambda x:(x["kind"]!="assess_counterexample",x["distinct_account_assessments"],x["challenge"]))
    return result[:3]
