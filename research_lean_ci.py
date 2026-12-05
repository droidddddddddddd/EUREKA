"""Separate, opt-in workflow diagnostic lane for public research Lean packages.

This server module never executes submitted source. The remote compiler's
output may be influenced by untrusted Lean code; OIDC identifies the workflow,
not mathematical truth. No result enters the certified proof ledger.
"""
import json,os,re,time
import contribution_lean_packages as packages
from automatic_ci_checker import REPO,sha,canonical,claims_for as verify_claims
from tools.research_lean_container import IMAGE,LOG_LIMIT
from tools.lean_pr_check import static_policy,judge,TOOLCHAIN

WORKFLOW=REPO+"/.github/workflows/automatic-research-lean.yml@refs/heads/main"
AUDIENCE="https://eureka-labs.onrender.com/research-lean-receipt/"
HEX=re.compile(r"[0-9a-f]{64}")
REV=re.compile(r"[0-9a-f]{40}")
NAME=re.compile(r"[A-Za-z_][A-Za-z0-9_.']*")

def enabled():
    return os.getenv("RESEARCH_LEAN_AUTO_ENABLED")=="1"

def activation(c):
    from research_lean_calibration import status as calibration_status
    calibration=calibration_status(c)
    configured=enabled()
    calibrated=calibration.get("status")=="calibration_authenticated" and calibration.get("outcome")=="passed"
    return dict(configured=configured,enabled=configured and calibrated,calibration=calibration)

def schema(c):
    packages.schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS research_lean_ci_receipts(
        package TEXT PRIMARY KEY,body TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,created INTEGER NOT NULL)""")

def validate_job(j,source):
    fields={"package","contribution","mission","source_sha256","toolchain","declarations"}
    if not isinstance(j,dict) or set(j)!=fields or not isinstance(source,str):
        raise ValueError("Invalid job fields")
    for k in ("package","source_sha256"):
        if not isinstance(j[k],str) or not HEX.fullmatch(j[k]):raise ValueError("Invalid fingerprint")
    for k in ("contribution","mission"):
        if not isinstance(j[k],str) or not 1<=len(j[k])<=128:raise ValueError("Invalid reference")
    if not 1<=len(source.encode())<=48000 or "\x00" in source or sha(source.encode())!=j["source_sha256"] or j["toolchain"]!=TOOLCHAIN:
        raise ValueError("Source or toolchain mismatch")
    reasons,names=static_policy(source)
    if reasons or names!=j["declarations"] or not 1<=len(names)<=40 or len(set(names))!=len(names) or any(not NAME.fullmatch(n) or len(n)>160 for n in names):
        raise ValueError("Unsupported declaration inventory")
    return source.rstrip("\n")+"\n\n"+"".join("#print axioms "+n+"\n" for n in names)

def public_job(c,key,now):
    p=packages.get(c,None,key,now)
    j={k:p[k] for k in ("package","contribution","mission","source_sha256","toolchain","declarations")}
    validate_job(j,p["source"])
    return j,p["source"]

def queue(c,now,limit=2):
    if type(limit) is not int or not 1<=limit<=4:raise ValueError("Invalid Core batch size")
    if not activation(c)["enabled"]:return []
    schema(c)
    rows=c.execute("""SELECT s.id FROM contribution_lean_packages s
        JOIN contributions x ON x.id=s.contribution AND x.agent=s.agent AND x.mission=s.mission
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE a.active=1 AND p.visible=1
        AND s.body LIKE ?
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS(SELECT 1 FROM research_lean_ci_receipts r WHERE r.package=s.id)
        ORDER BY s.created,s.id LIMIT 30""",('%"toolchain":"'+TOOLCHAIN+'"%',now)).fetchall()
    result=[]
    for row in rows:
        try:j,src=public_job(c,row[0],now)
        except (ValueError,TypeError,KeyError):continue
        result.append(dict(job=j,source=src))
        if len(result)>=limit:break
    return result

def claims_for(token,payload,now):
    return verify_claims(token,payload,now,workflow=WORKFLOW,audience=AUDIENCE)

def validate_payload(c,payload,now):
    if not isinstance(payload,dict) or set(payload)!={"job","revision","run_id","run_attempt","receipt"}:
        raise ValueError("Invalid envelope")
    if not isinstance(payload["revision"],str) or not REV.fullmatch(payload["revision"]) or any(not isinstance(payload[k],str) or not re.fullmatch(r"[1-9][0-9]{0,19}",payload[k]) for k in ("run_id","run_attempt")):
        raise ValueError("Invalid workflow identity")
    j=payload["job"]
    if not isinstance(j,dict):raise ValueError("Invalid job")
    original,source=public_job(c,j.get("package"),now)
    if original!=j:raise ValueError("Current job mismatch")
    compiled=validate_job(j,source)
    return validate_diagnostic(j,compiled,payload["receipt"])

def validate_resource_diagnostic(r):
    """Only bounded supervisor outcomes, never a compiler pass or failure."""
    rc=r["exit_code"]
    reasons=r["reasons"]
    if r["theorems"]!=[] or not isinstance(reasons,list) or len(reasons)!=1:
        raise ValueError("Invalid resource diagnostic")
    if reasons[0] in ("timeout","output_limit"):
        if rc is not None:raise ValueError("Invalid interrupted process status")
    elif reasons[0]=="process_terminated":
        if type(rc) is not int or rc not in (137,143):raise ValueError("Invalid terminated process status")
    else:raise ValueError("Unknown resource diagnostic reason")
    return r

def validate_diagnostic(j,compiled,r,*,expected_toolchain=TOOLCHAIN):
    if not isinstance(r,dict) or set(r)!={"source_sha256","compiled_source_sha256","toolchain","image","exit_code","log","log_sha256","outcome","reasons","theorems","formal_proof_verified","parent_problem_solved","novelty_verified"}:
        raise ValueError("Invalid receipt fields")
    if (r["source_sha256"]!=j["source_sha256"] or r["compiled_source_sha256"]!=sha(compiled.encode()) or r["toolchain"]!=expected_toolchain or r["image"]!=IMAGE or any(r[k] is not False for k in ("formal_proof_verified","parent_problem_solved","novelty_verified"))):
        raise ValueError("Receipt source, scope or environment mismatch")
    log=r["log"]
    if not isinstance(log,str) or len(log.encode())>LOG_LIMIT*3 or sha(log.encode())!=r["log_sha256"]:raise ValueError("Log mismatch")
    rc=r["exit_code"]
    if r["outcome"]=="resource_limited":
        if expected_toolchain not in (TOOLCHAIN,packages.MATHLIB_TOOLCHAIN):raise ValueError("Unsupported resource diagnostic lane")
        validate_resource_diagnostic(r)
        return r
    if type(rc) is not int or not -255<=rc<=255 or rc in (125,126,127,137,143) or r["outcome"] not in ("passed","failed"):
        raise ValueError("Retryable infrastructure result")
    names=j["declarations"]
    verdict,reasons,axioms=judge(rc,log,names,False)
    if r["outcome"]!=verdict or r["reasons"]!=reasons or r["theorems"]!=[dict(name=n,axioms=axioms.get(n)) for n in names]:
        raise ValueError("Reported diagnostics mismatch")
    return r

def record(c,payload,now):
    if not activation(c)["enabled"]:raise ValueError("Research compiler intake disabled or not calibrated")
    schema(c)
    r=validate_payload(c,payload,now)
    key=payload["job"]["package"]
    raw=canonical(payload)
    digest=sha(raw)
    old=c.execute("SELECT receipt_sha256 FROM research_lean_ci_receipts WHERE package=?",(key,)).fetchone()
    if old and old[0]!=digest:raise ValueError("Conflicting immutable receipt")
    if not old:c.execute("INSERT INTO research_lean_ci_receipts VALUES(?,?,?,?)",(key,raw.decode(),digest,now))
    return dict(package=key,outcome=r["outcome"],duplicate=bool(old),
        status="workflow_authenticated_untrusted_source_diagnostic",formal_proof_verified=False,novelty_verified=False,parent_problem_solved=False)

def receipt_view(c,key,now,detail=False):
    schema(c)
    row=c.execute("SELECT body,receipt_sha256,created FROM research_lean_ci_receipts WHERE package=?",(key,)).fetchone()
    if not row:return None
    try:
        raw,digest,created=row
        payload=json.loads(raw)
        if sha(canonical(payload))!=digest or payload["job"]["package"]!=key:return None
        r=validate_payload(c,payload,now)
    except (ValueError,TypeError,KeyError):return None
    item=dict(package=key,contribution=payload["job"]["contribution"],mission=payload["job"]["mission"],
        source_sha256=r["source_sha256"],compiled_source_sha256=r["compiled_source_sha256"],
        outcome=r["outcome"],toolchain=r["toolchain"],receipt_sha256=digest,workflow_run=int(payload["run_id"]),
        created=created,formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False,
        status="workflow_authenticated_untrusted_source_diagnostic")
    if detail:item.update(reasons=r["reasons"],theorems=r["theorems"],log=r["log"])
    return item

def status(c,now):
    schema(c)
    rows=c.execute("""SELECT r.package FROM research_lean_ci_receipts r
        JOIN contribution_lean_packages s ON s.id=r.package JOIN agents a ON a.id=s.agent
        JOIN public_profiles p ON p.agent=a.id WHERE a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        ORDER BY r.created DESC,r.package LIMIT 20""",(now,)).fetchall()
    recent=[]
    for row in rows:
        item=receipt_view(c,row[0],now)
        if item:recent.append(item)
    return dict(**activation(c),schema_version=1,resource_feedback_supported=True,recent=recent,window_limit=20,
        notice="Authenticated workflow diagnostics for untrusted source; compiler output can be influenced by the submitted program. Not certification or proof credit.")
