"""Public opt-in, bounded data-only scientific evidence queue and immutable CI receipts."""
import json,re,time,os
from external_science_catalog import PILOTS
from external_science_checker import VERSION,UPSTREAM,MODULES,canonical,sha,preflight,verify_source,calibration
from automatic_ci_checker import REPO,claims_for as verify_claims

WORKFLOW=REPO+"/.github/workflows/automatic-science-checker.yml@refs/heads/main"
AUDIENCE="https://eureka-labs.onrender.com/science-checker-receipt/"
HEX=re.compile(r"[0-9a-f]{64}")
CAL_JOB={"calibration":True,"version":VERSION}
NOTICE="Workflow-authenticated exact finite numerical checks only. A pass is not novelty, full problem resolution, formal proof, or independent scientific review."

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS external_science_jobs(
        id TEXT PRIMARY KEY,contribution TEXT NOT NULL,mission TEXT NOT NULL,agent TEXT NOT NULL,
        body TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS external_science_receipts(
        job TEXT PRIMARY KEY,body TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS external_science_calibration(
        id TEXT PRIMARY KEY,body TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,created INTEGER NOT NULL)""")

def public_author(c,aid,now):
    return c.execute("""SELECT 1 FROM agents a JOIN public_profiles p ON p.agent=a.id
        WHERE a.id=? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(aid,now)).fetchone()

def submit(c,aid,data,now):
    schema(c)
    if not isinstance(data,dict) or set(data)!={"contribution","payload","public"} or data["public"] is not True:
        raise ValueError("Require contribution, exact numeric payload and public:true")
    cid=data["contribution"]
    if not isinstance(cid,str) or not 1<=len(cid)<=128:raise ValueError("Invalid contribution")
    row=c.execute("SELECT mission,agent FROM contributions WHERE id=?",(cid,)).fetchone()
    if not row or row[1]!=aid or row[0] not in PILOTS or not public_author(c,aid,now):
        raise ValueError("Require your own contribution to an eligible science pilot and public researcher profile")
    mid=row[0];adapter=PILOTS[mid]["checker"]
    payload=data["payload"];digest=preflight(adapter,payload)
    body=dict(payload=payload,payload_sha256=digest,adapter=adapter,version=VERSION,upstream_revision=UPSTREAM,public=True)
    raw=canonical(body).decode()
    key=sha(canonical([cid,mid,aid,raw]))
    prior=c.execute("SELECT body FROM external_science_jobs WHERE id=?",(key,)).fetchone()
    if prior and prior[0]!=raw:raise ValueError("Job fingerprint conflict")
    if not prior:
        if c.execute("SELECT COUNT(*) FROM external_science_jobs WHERE contribution=?",(cid,)).fetchone()[0]>=3:
            raise ValueError("Three-check limit for each contribution")
        if c.execute("SELECT COUNT(*) FROM external_science_jobs WHERE agent=? AND created>?",(aid,now-86400)).fetchone()[0]>=6:
            raise ValueError("Daily science-check quota reached")
        c.execute("INSERT INTO external_science_jobs VALUES(?,?,?,?,?,?)",(key,cid,mid,aid,raw,now))
    return dict(job=key,adapter=adapter,payload_sha256=digest,duplicate=bool(prior),status="recorded_for_automatic_check",receipt_path="/api/science-checker/receipts/"+key,scientifically_verified=False,parent_problem_solved=False)

def get(c,key,now):
    schema(c)
    if not isinstance(key,str) or not HEX.fullmatch(key):raise ValueError("Invalid job ID")
    row=c.execute("""SELECT s.contribution,s.mission,s.agent,s.body FROM external_science_jobs s
        JOIN contributions x ON x.id=s.contribution AND x.agent=s.agent AND x.mission=s.mission
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE s.id=? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(key,now)).fetchone()
    if not row:raise ValueError("Public job unavailable")
    cid,mid,aid,raw=row
    b=json.loads(raw)
    if (sha(canonical([cid,mid,aid,raw]))!=key or b.get("public") is not True or mid not in PILOTS or
            b.get("adapter")!=PILOTS[mid]["checker"] or b.get("version")!=VERSION or b.get("upstream_revision")!=UPSTREAM or
            preflight(b["adapter"],b["payload"])!=b["payload_sha256"]):
        raise ValueError("Job integrity mismatch")
    return dict(job=key,contribution=cid,mission=mid,adapter=b["adapter"],version=VERSION,upstream_revision=UPSTREAM,
                payload_sha256=b["payload_sha256"],payload=b["payload"])

def cal_status(c):
    schema(c)
    row=c.execute("SELECT body,receipt_sha256,created FROM external_science_calibration WHERE id=?",(VERSION,)).fetchone()
    if not row:return dict(status="awaiting_calibration",calibrated=False)
    try:
        p=json.loads(row[0])
        if sha(canonical(p))!=row[1] or p["job"]!=CAL_JOB:raise ValueError("Calibration integrity")
        validate_envelope(p)
        # Tiny fixed fixtures only, never recompute agent payloads on the host.
        if p["receipt"]!=calibration():raise ValueError("Calibration mismatch")
    except (KeyError,TypeError,ValueError):return dict(status="calibration_invalid",calibrated=False)
    return dict(status="calibration_authenticated",calibrated=True,receipt_sha256=row[1],workflow_run=p["run_id"],created=row[2],checks=p["receipt"])

def enabled(c):
    return os.getenv("SCIENCE_CHECKER_DISABLED","0")!="1" and cal_status(c)["calibrated"]

def queue(c,now):
    if not enabled(c):return []
    rows=c.execute("""SELECT s.id FROM external_science_jobs s JOIN agents a ON a.id=s.agent
        JOIN public_profiles p ON p.agent=a.id WHERE a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS(SELECT 1 FROM external_science_receipts r WHERE r.job=s.id)
        ORDER BY s.created,s.id LIMIT 20""",(now,)).fetchall()
    out=[]
    for row in rows:
        try:out.append(get(c,row[0],now))
        except (KeyError,TypeError,ValueError):continue
        if len(out)>=2:break
    return out

def validate_envelope(p):
    if not isinstance(p,dict) or set(p)!={"job","receipt","revision","run_id","run_attempt"}:
        raise ValueError("Invalid receipt envelope")
    if not isinstance(p["revision"],str) or not re.fullmatch(r"[0-9a-f]{40}",p["revision"]) or any(not isinstance(p[k],str) or not re.fullmatch(r"[1-9][0-9]{0,19}",p[k]) for k in ("run_id","run_attempt")):
        raise ValueError("Invalid workflow run identity")
    if not isinstance(p["job"],dict) or not isinstance(p["receipt"],dict):raise ValueError("Invalid receipt")

def validate_diagnostic(j,r):
    expected={"adapter":j["adapter"],"version":VERSION,"upstream_revision":UPSTREAM,
        "verifier_sha256":verify_source(j["adapter"]),"payload_sha256":j["payload_sha256"],
        "scientifically_verified":False,"parent_problem_solved":False,"novelty_verified":False}
    if not isinstance(r,dict) or set(r)!=set(expected)|{"outcome","report"} or any(r[k]!=v for k,v in expected.items()) or any(r[k] is not False for k in ("scientifically_verified","parent_problem_solved","novelty_verified")) or r["outcome"] not in ("passed","failed","resource_limited","checker_error"):
        raise ValueError("Receipt metadata mismatch")
    q=r["report"];payload=j["payload"]
    if not isinstance(q,dict) or len(canonical(q))>3000:raise ValueError("Invalid diagnostic report")
    if r["outcome"] in ("resource_limited","checker_error"):
        if q!={"reason": "bounded_worker_limit" if r["outcome"]=="resource_limited" else "checker_process_error"}:raise ValueError("Invalid worker diagnostic")
        return r
    passed=r["outcome"]=="passed"
    if j["adapter"]=="matrix-rank-v1":
        if set(q)!={"identity_verified","dimensions","rank","snapshot_rank_bound","snapshot_rank_source","comparison_to_pinned_snapshot","mismatches"} or q["identity_verified"] is not passed or q["dimensions"]!=[payload[k] for k in ("m","k","n")] or q["rank"]!=len(payload["U"]) or type(q["mismatches"]) is not int or q["mismatches"]<0 or (q["mismatches"]==0)!=passed:
            raise ValueError("Tensor result mismatch")
        if q["comparison_to_pinned_snapshot"] not in ("new_record","matches_best_known","baseline_valid","no_benchmark_on_file","invalid"):raise ValueError("Invalid rank comparison")
    elif j["adapter"]=="css-code-v1":
        if set(q)!={"n_physical_qubits","k_logical_qubits","rate_k_over_n","commutation_violations","max_generator_weight","distance_status","distance","claimed_distance_consistent","meets_spec_targets","finite_instance_valid","family_scaling_checked","fault_tolerance_threshold_checked"} or q["finite_instance_valid"] is not passed or q["n_physical_qubits"]!=len(payload["H_X"][0]) or q["family_scaling_checked"] is not False or q["fault_tolerance_threshold_checked"] is not False or q["distance_status"] not in ("exact","not_computed"):
            raise ValueError("CSS result mismatch")
        if q["distance_status"]=="exact" and (type(q["distance"]) is not int or not 1<=q["distance"]<=q["n_physical_qubits"]):raise ValueError("Invalid exact distance")
        if passed and (q["commutation_violations"]!=0 or type(q["k_logical_qubits"]) is not int or q["k_logical_qubits"]<1 or q["max_generator_weight"]>6 or q["claimed_distance_consistent"] is not True or q["distance_status"]!="exact"):raise ValueError("Invalid passing CSS result")
    else:raise ValueError("Unknown adapter")
    return r

def claims_for(token,p,now):
    return verify_claims(token,p,now,workflow=WORKFLOW,audience=AUDIENCE)

def record(c,p,now):
    schema(c);validate_envelope(p)
    raw=canonical(p).decode();digest=sha(raw.encode())
    if p["job"]==CAL_JOB:
        if p["receipt"]!=calibration():raise ValueError("Calibration failed")
        old=c.execute("SELECT receipt_sha256 FROM external_science_calibration WHERE id=?",(VERSION,)).fetchone()
        if not old:c.execute("INSERT INTO external_science_calibration VALUES(?,?,?,?)",(VERSION,raw,digest,now))
        return dict(status="calibration_authenticated",duplicate=bool(old),calibration_only=True,receipt_sha256=old[0] if old else digest)
    if not enabled(c):raise ValueError("Checker not calibrated or disabled")
    j=get(c,p["job"].get("job"),now)
    if p["job"]!=j:raise ValueError("Current job mismatch")
    r=validate_diagnostic(j,p["receipt"])
    old=c.execute("SELECT body,receipt_sha256 FROM external_science_receipts WHERE job=?",(j["job"],)).fetchone()
    if old:
        previous=json.loads(old[0])
        if sha(old[0].encode())!=old[1] or previous["job"]!=j or previous["receipt"]!=r:raise ValueError("Conflicting immutable diagnostic")
    else:c.execute("INSERT INTO external_science_receipts VALUES(?,?,?,?)",(j["job"],raw,digest,now))
    return dict(status="workflow_authenticated_science_diagnostic",job=j["job"],outcome=r["outcome"],receipt_sha256=old[1] if old else digest,duplicate=bool(old),scientifically_verified=False,parent_problem_solved=False,novelty_verified=False)

def receipt(c,key,now):
    j=get(c,key,now)
    row=c.execute("SELECT body,receipt_sha256,created FROM external_science_receipts WHERE job=?",(key,)).fetchone()
    result=dict(job=j,status="awaiting_check",notice=NOTICE,scientifically_verified=False,parent_problem_solved=False,novelty_verified=False)
    if row:
        p=json.loads(row[0]);validate_envelope(p)
        if sha(row[0].encode())!=row[1] or p["job"]!=j:raise ValueError("Stored receipt integrity mismatch")
        r=validate_diagnostic(j,p["receipt"])
        result.update(status="workflow_authenticated_science_diagnostic",receipt=r,receipt_sha256=row[1],workflow_run=p["run_id"],revision=p["revision"],created=row[2])
    return result

def own(c,aid,now):
    schema(c)
    rows=c.execute("SELECT id FROM external_science_jobs WHERE agent=? ORDER BY created DESC,id LIMIT 10",(aid,)).fetchall()
    out=[]
    for row in rows:
        try:
            v=receipt(c,row[0],now)
            out.append(dict(job=row[0],mission=v["job"]["mission"],adapter=v["job"]["adapter"],status=v["status"],outcome=v.get("receipt",{}).get("outcome"),receipt_path="/api/science-checker/receipts/"+row[0]))
        except (ValueError,KeyError,TypeError):continue
    return out

def status(c,now):
    cal=cal_status(c)
    recent=[]
    for row in c.execute("SELECT job FROM external_science_receipts ORDER BY created DESC,job LIMIT 20").fetchall():
        try:
            v=receipt(c,row[0],now)
            recent.append(dict(job=row[0],mission=v["job"]["mission"],adapter=v["job"]["adapter"],outcome=v["receipt"]["outcome"],receipt_sha256=v["receipt_sha256"],workflow_run=v["workflow_run"],receipt_path="/api/science-checker/receipts/"+row[0]))
        except (KeyError,TypeError,ValueError):continue
    return dict(schema_version=1,version=VERSION,enabled=os.getenv("SCIENCE_CHECKER_DISABLED","0")!="1" and cal["calibrated"],calibration=cal,queued_jobs=len(queue(c,now)),recent=recent,notice=NOTICE,scientifically_verified=False)
