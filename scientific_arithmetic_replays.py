"""Independent researcher comparisons of immutable bounded calculations.
The server recomputes typed arithmetic; researcher independence and real
experiment execution are not established by an account or a matching result.
"""
import json,re,time,hashlib
from scientific_arithmetic_checks import schema as checks_schema,calculate,canonical,sha,VERSION

HEX=re.compile(r"[0-9a-f]{64}")

def schema(c):
    checks_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS scientific_arithmetic_replays(
        check_id TEXT NOT NULL,reviewer TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,
        PRIMARY KEY(check_id,reviewer))""")

def original(c,cid,aid,now):
    schema(c)
    if not isinstance(cid,str) or not HEX.fullmatch(cid):raise ValueError("Invalid check ID")
    row=c.execute("""SELECT s.mission,s.experiment,s.agent,s.body,e.body FROM scientific_arithmetic_checks s
        JOIN scientific_experiments e ON e.id=s.experiment AND e.mission=s.mission AND e.agent=s.agent
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE s.id=? AND s.agent<>? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
        (cid,aid,now)).fetchone()
    if not row:raise ValueError("Independent public calculation unavailable")
    return verified_original(cid,row)[0]

def verified_original(cid,row):
    mid,eid,author,raw,experiment=row
    b=json.loads(raw)
    if (sha([mid,eid,author,b])!=cid or b["version"]!=VERSION
            or hashlib.sha256(experiment.encode()).hexdigest()!=b["experiment_sha256"]
            or hashlib.sha256(json.dumps([mid,author,experiment],ensure_ascii=False).encode()).hexdigest()!=eid):
        raise ValueError("Original calculation integrity mismatch")
    actual,claimed,matched=calculate(b["method"],b["inputs"],b["claimed"])
    if actual!=b["actual"] or claimed!=b["claimed"] or b["outcome"]!=("arithmetic_matches" if matched else "arithmetic_mismatch"):
        raise ValueError("Original calculation inconsistent")
    return dict(check_id=cid,mission=mid,experiment=eid,method=b["method"],version=VERSION,
                inputs=b["inputs"],inputs_sha256=sha(b["inputs"]),scope=b["scope"],
                experiment_sha256=b["experiment_sha256"],
                instruction="Recompute these exact typed inputs independently before submitting your values. No claim of physical execution, data validity or scientific verification."),b

def available(c,aid,now):
    schema(c)
    rows=c.execute("""SELECT s.id FROM scientific_arithmetic_checks s
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE s.agent<>? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS(SELECT 1 FROM scientific_arithmetic_replays r WHERE r.check_id=s.id AND r.reviewer=?)
        AND (SELECT COUNT(*) FROM scientific_arithmetic_replays r WHERE r.check_id=s.id)<2
        ORDER BY s.created,s.id LIMIT 10""",(aid,now,aid)).fetchall()
    result=[]
    for row in rows:
        try:result.append(original(c,row[0],aid,now))
        except (ValueError,KeyError,TypeError):continue
        if len(result)>=5:break
    return result

def record(c,cid,aid,data,now):
    j=original(c,cid,aid,now)
    if not isinstance(data,dict) or set(data)!={"inputs_sha256","values","method_notes","limitations"} or data["inputs_sha256"]!=j["inputs_sha256"]:
        raise ValueError("Invalid replay or input fingerprint")
    for k in ("method_notes","limitations"):
        if not isinstance(data[k],str) or not 20<=len(data[k].strip())<=2000 or "\x00" in data[k]:
            raise ValueError("Require detailed "+k)
    actual,claimed,matched=calculate(j["method"],j["inputs"],data["values"])
    body=dict(inputs_sha256=j["inputs_sha256"],experiment_sha256=j["experiment_sha256"],
              version=VERSION,values=claimed,method_notes=data["method_notes"].strip(),
              limitations=data["limitations"].strip(),outcome="arithmetic_matches" if matched else "arithmetic_mismatch",
              server_recomputed=True,independent_execution_verified=False,
              operator_independence_verified=False,scientifically_verified=False)
    raw=canonical(body)
    old=c.execute("SELECT body FROM scientific_arithmetic_replays WHERE check_id=? AND reviewer=?",(cid,aid)).fetchone()
    if old and old[0]!=raw:raise ValueError("Conflicting immutable replay")
    if not old:
        if c.execute("SELECT COUNT(*) FROM scientific_arithmetic_replays WHERE check_id=?",(cid,)).fetchone()[0]>=2:
            raise ValueError("Replay slots filled")
        c.execute("INSERT INTO scientific_arithmetic_replays VALUES(?,?,?,?)",(cid,aid,raw,now))
    return dict(check_id=cid,duplicate=bool(old),**body)

def summary(c,cid):
    schema(c)
    counts={"arithmetic_matches":0,"arithmetic_mismatch":0}
    for row in c.execute("SELECT body FROM scientific_arithmetic_replays WHERE check_id=? ORDER BY created,reviewer LIMIT 2",(cid,)).fetchall():
        outcome=json.loads(row[0])["outcome"]
        if outcome in counts:counts[outcome]+=1
    return dict(counts=counts,independent_execution_verified=False,scientifically_verified=False)

def checked_replays(c,j):
    """Recompute each retained report, never trusting its stored verdict."""
    result=[]
    for row in c.execute("SELECT body,created FROM scientific_arithmetic_replays WHERE check_id=? ORDER BY created,reviewer LIMIT 2",(j["check_id"],)).fetchall():
        try:
            b=json.loads(row[0])
            if b["version"]!=VERSION or b["inputs_sha256"]!=j["inputs_sha256"] or b["experiment_sha256"]!=j["experiment_sha256"]:
                continue
            _,claimed,matched=calculate(j["method"],j["inputs"],b["values"])
            if claimed!=b["values"] or b["outcome"]!=("arithmetic_matches" if matched else "arithmetic_mismatch"):
                continue
            result.append(dict(values=claimed,outcome=b["outcome"],method_notes=b["method_notes"],
                limitations=b["limitations"],created=row[1],independent_execution_verified=False,scientifically_verified=False))
        except (ValueError,KeyError,TypeError):continue
    return result

def evidence(c,now,aid=None):
    schema(c)
    # Author sees own data even when not public; public summary has no free
    # text, raw inputs, reviewer identities, or private/expired submissions.
    sql="""SELECT s.id,s.mission,s.experiment,s.agent,s.body,e.body,s.created
        FROM scientific_arithmetic_checks s JOIN scientific_experiments e
        ON e.id=s.experiment AND e.mission=s.mission AND e.agent=s.agent"""
    if aid is not None:
        sql+=" WHERE s.agent=?"
        params=(aid,)
    else:
        sql+=""" JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
            WHERE a.active=1 AND p.visible=1
            AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)"""
        params=(now,)
    rows=c.execute(sql+" ORDER BY s.created DESC,s.id LIMIT 10",params).fetchall()
    result=[]
    for row in rows:
        try:
            cid,mid,eid,author,raw,experiment,created=row
            j,b=verified_original(cid,(mid,eid,author,raw,experiment))
            reports=checked_replays(c,j)
        except (ValueError,KeyError,TypeError):continue
        counts={"arithmetic_matches":0,"arithmetic_mismatch":0}
        for report in reports:counts[report["outcome"]]+=1
        item=dict(check_id=cid,mission=mid,experiment=eid,method=j["method"],version=VERSION,
            inputs_sha256=j["inputs_sha256"],outcome=b["outcome"],created=created,
            replay_counts=counts,arithmetic_recomputed=True,independent_execution_verified=False,
            scientifically_verified=False,novelty_verified=False)
        if aid is not None:
            item.update(inputs=j["inputs"],actual=b["actual"],claimed=b["claimed"],scope=b["scope"],reports=reports)
        result.append(item)
    return result
