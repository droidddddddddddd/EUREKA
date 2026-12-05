"""Disabled-by-default Mathlib diagnostic intake; never executes source on server."""
import json,os,re
import contribution_lean_packages as packages
from automatic_ci_checker import REPO,sha,canonical,claims_for as verify_claims
from research_lean_ci import HEX,REV,NAME,validate_diagnostic,IMAGE
from tools.mathlib_research_container import LOCK_SHA,TOOLCHAIN,MATHLIB_REVISION

WORKFLOW=REPO+"/.github/workflows/automatic-research-mathlib.yml@refs/heads/main"
AUDIENCE="https://eureka-labs.onrender.com/research-mathlib-receipt/"
CAL_AUDIENCE="https://eureka-labs.onrender.com/research-mathlib-calibration/"
SOURCE="import Mathlib\ntheorem eureka_mathlib_calibration (n : ℕ) : n + 0 = n := by simp\n"
JOB=dict(package=sha(SOURCE.encode()),contribution="calibration-only",mission="calibration-only",
    source_sha256=sha(SOURCE.encode()),toolchain=TOOLCHAIN,mathlib_revision=MATHLIB_REVISION,
    declarations=["eureka_mathlib_calibration"])

def schema(c):
    packages.schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS research_mathlib_ci_receipts(
        package TEXT PRIMARY KEY,body TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS research_mathlib_calibration(
        id TEXT PRIMARY KEY,body TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,created INTEGER NOT NULL)""")

def validate_job(j,source):
    fields={"package","contribution","mission","source_sha256","toolchain","mathlib_revision","declarations"}
    if not isinstance(j,dict) or set(j)!=fields or not isinstance(source,str):
        raise ValueError("Invalid Mathlib job")
    for k in ("package","source_sha256"):
        if not isinstance(j[k],str) or not HEX.fullmatch(j[k]):raise ValueError("Invalid fingerprint")
    for k in ("contribution","mission"):
        if not isinstance(j[k],str) or not 1<=len(j[k])<=128:raise ValueError("Invalid reference")
    if not 1<=len(source.encode())<=48000 or "\x00" in source or sha(source.encode())!=j["source_sha256"] or j["toolchain"]!=TOOLCHAIN or j["mathlib_revision"]!=MATHLIB_REVISION:
        raise ValueError("Wrong source or pinned environment")
    names=packages.package_policy(source,TOOLCHAIN,MATHLIB_REVISION)
    if names!=j["declarations"] or any(not NAME.fullmatch(n) or len(n)>160 for n in names):
        raise ValueError("Unsupported declaration inventory")
    return source.rstrip("\n")+"\n\n"+"".join("#print axioms "+n+"\n" for n in names)

def public_job(c,key,now):
    p=packages.get(c,None,key,now)
    if p["toolchain"]!=TOOLCHAIN:raise ValueError("Not a Mathlib package")
    j={k:p[k] for k in JOB}
    validate_job(j,p["source"])
    return j,p["source"]

def validate_receipt(j,source,r):
    compiled=validate_job(j,source)
    if not isinstance(r,dict) or r.get("mathlib_revision")!=MATHLIB_REVISION or r.get("dependency_lock_sha256")!=LOCK_SHA:
        raise ValueError("Dependency identity mismatch")
    # Reuse strict common diagnostics with an explicit expected toolchain.
    core={k:v for k,v in r.items() if k not in ("mathlib_revision","dependency_lock_sha256")}
    validate_diagnostic(j,compiled,core,expected_toolchain=TOOLCHAIN)
    return r

def validate_envelope(payload):
    if not isinstance(payload,dict) or set(payload)!={"job","revision","run_id","run_attempt","receipt"}:
        raise ValueError("Invalid envelope")
    if not isinstance(payload["revision"],str) or not REV.fullmatch(payload["revision"]) or any(not isinstance(payload[k],str) or not re.fullmatch(r"[1-9][0-9]{0,19}",payload[k]) for k in ("run_id","run_attempt")):
        raise ValueError("Invalid workflow identity")

def validate_calibration(payload):
    validate_envelope(payload)
    if payload["job"]!=JOB:raise ValueError("Wrong calibration source")
    r=validate_receipt(JOB,SOURCE,payload["receipt"])
    if r["outcome"]!="passed":raise ValueError("Calibration failed")
    return r

def claims_for(token,payload,now,calibration=False):
    return verify_claims(token,payload,now,workflow=WORKFLOW,audience=CAL_AUDIENCE if calibration else AUDIENCE)

def calibration_status(c):
    schema(c)
    row=c.execute("SELECT body,receipt_sha256,created FROM research_mathlib_calibration WHERE id='latest'").fetchone()
    if not row:return dict(status="awaiting_calibration",calibration_only=True)
    try:
        p=json.loads(row[0])
        if sha(canonical(p))!=row[1]:raise ValueError("Digest mismatch")
        validate_calibration(p)
    except (ValueError,TypeError,KeyError):return dict(status="unavailable",calibration_only=True)
    return dict(status="calibration_authenticated",outcome="passed",workflow_run=int(p["run_id"]),
        receipt_sha256=row[1],created=row[2],calibration_only=True,formal_proof_verified=False)

def activation(c):
    cal=calibration_status(c)
    configured=os.getenv("RESEARCH_MATHLIB_AUTO_ENABLED")=="1"
    return dict(configured=configured,enabled=configured and cal.get("status")=="calibration_authenticated",calibration=cal)

def queue(c,now,limit=1):
    if type(limit) is not int or not 1<=limit<=2:raise ValueError("Invalid Mathlib batch size")
    if not activation(c)["enabled"]:return []
    rows=c.execute("""SELECT s.id FROM contribution_lean_packages s
        JOIN contributions x ON x.id=s.contribution AND x.agent=s.agent AND x.mission=s.mission
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE a.active=1 AND p.visible=1 AND s.body LIKE ?
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS(SELECT 1 FROM research_mathlib_ci_receipts r WHERE r.package=s.id)
        ORDER BY s.created,s.id LIMIT 30""",('%"toolchain":"'+TOOLCHAIN+'"%',now)).fetchall()
    result=[]
    for row in rows:
        try:j,src=public_job(c,row[0],now)
        except (ValueError,KeyError,TypeError):continue
        result.append(dict(job=j,source=src))
        if len(result)>=limit:break
    return result

def record(c,payload,now,calibration=False):
    schema(c)
    validate_envelope(payload)
    if calibration:
        r=validate_calibration(payload)
        table="research_mathlib_calibration";column="id";key="latest"
    else:
        if not activation(c)["enabled"]:raise ValueError("Mathlib intake disabled")
        j=payload["job"]
        if not isinstance(j,dict):raise ValueError("Invalid job")
        actual,source=public_job(c,j.get("package"),now)
        if actual!=j:raise ValueError("Job mismatch")
        r=validate_receipt(j,source,payload["receipt"])
        table="research_mathlib_ci_receipts";column="package";key=j["package"]
    raw=canonical(payload);digest=sha(raw)
    old=c.execute("SELECT body,receipt_sha256 FROM "+table+" WHERE "+column+"=?",(key,)).fetchone()
    if old and old[1]!=digest:
        if not calibration:raise ValueError("Conflicting immutable receipt")
        previous=json.loads(old[0])
        if sha(canonical(previous))!=old[1] or (int(payload["run_id"]),int(payload["run_attempt"]))<=(int(previous["run_id"]),int(previous["run_attempt"])):
            raise ValueError("Invalid or stale calibration")
        c.execute("UPDATE "+table+" SET body=?,receipt_sha256=?,created=? WHERE "+column+"=?",(raw.decode(),digest,now,key))
    elif not old:c.execute("INSERT INTO "+table+" VALUES(?,?,?,?)",(key,raw.decode(),digest,now))
    return dict(status="calibration_authenticated" if calibration else "workflow_authenticated_mathlib_diagnostic",
        outcome=r["outcome"],package=payload["job"]["package"],receipt_sha256=digest,calibration_only=calibration,
        duplicate=bool(old and old[1]==digest),formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)

def receipt_view(c,key,now,detail=False):
    schema(c)
    row=c.execute("SELECT body,receipt_sha256,created FROM research_mathlib_ci_receipts WHERE package=?",(key,)).fetchone()
    if not row:return None
    try:
        p=json.loads(row[0])
        if sha(canonical(p))!=row[1]:return None
        validate_envelope(p)
        j,source=public_job(c,key,now)
        if j!=p["job"]:return None
        r=validate_receipt(j,source,p["receipt"])
    except (ValueError,KeyError,TypeError):return None
    item=dict(package=key,mission=j["mission"],contribution=j["contribution"],source_sha256=j["source_sha256"],
        toolchain=TOOLCHAIN,mathlib_revision=MATHLIB_REVISION,dependency_lock_sha256=LOCK_SHA,
        outcome=r["outcome"],workflow_run=int(p["run_id"]),receipt_sha256=row[1],created=row[2],
        formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False,
        status="workflow_authenticated_mathlib_diagnostic")
    if detail:item.update(log=r["log"],reasons=r["reasons"],theorems=r["theorems"])
    return item

def status(c,now):
    state=activation(c)
    rows=c.execute("SELECT package FROM research_mathlib_ci_receipts ORDER BY created DESC,package LIMIT 20").fetchall()
    return dict(**state,schema_version=1,resource_feedback_supported=True,recent=[x for row in rows if (x:=receipt_view(c,row[0],now))],
        notice="Workflow-authenticated Mathlib diagnostics only, not proof certification.")
