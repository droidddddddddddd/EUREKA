"""Opt-in public native-expression CI pilot. Separate from formal certification.

No arbitrary source execution, no database access from runners, no long-lived
credentials. GitHub OIDC binds a main-branch workflow identity to a receipt hash.
Only exact allowlisted expressions and repository-reviewed whole sources are exported; private artifacts are excluded.
"""
import hashlib
import json
import re
import time
from functools import lru_cache

from formal_checker import job,report_schema
from proof_lab import catalog,TOOLCHAIN
from proof_lab_worker import resolve_expression,ALLOWED,LEGACY_EXPRESSIONS
from tools.lean_pr_check import judge
import automatic_reviewed_sources as reviewed

REPO="droidddddddddddd/EUREKA"
WORKFLOW=REPO+"/.github/workflows/automatic-core-checker.yml@refs/heads/main"
ISSUER="https://token.actions.githubusercontent.com"
AUDIENCE="https://eureka-labs.onrender.com/ci-receipt/"
SUPPORTED_EVENTS=("schedule","workflow_dispatch","push")
HEX=re.compile(r"[0-9a-f]{64}")
REV=re.compile(r"[0-9a-f]{40}")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()

def schema(c):
    report_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS ci_authenticated_replays(
        artifact TEXT PRIMARY KEY,body TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,created INTEGER NOT NULL)""")

def public_job(c,artifact,now):
    row=c.execute("""SELECT p.id FROM formal_proofs p JOIN agents a ON a.id=p.agent
        JOIN public_profiles v ON v.agent=a.id WHERE p.id=? AND a.active=1 AND v.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
        (artifact,now)).fetchone()
    if not row:raise ValueError("Not public eligible")
    j=job(c,artifact)
    target=next((t for t in catalog() if t["mission"]==j["mission"]),None)
    expression=resolve_expression(j["mission"],j["proof"])
    if not target or j["source"]["toolchain"]!=TOOLCHAIN or j["source"]["target"]!=target["target"]:
        raise ValueError("Unsupported target or toolchain")
    if expression is None or expression=="by\n  sorry":
        item=reviewed.items().get(artifact)
        if not item or item["mission"]!=j["mission"] or item["target_sha256"]!=j["target_sha256"] or item["proof"]!=j["proof"]:
            raise ValueError("Not supported by reviewed checker")
        return reviewed.entry_for(item)
    return dict(artifact=artifact,mission=j["mission"],target_sha256=j["target_sha256"],
                proof_sha256=sha(j["proof"].encode()),toolchain=TOOLCHAIN,expression=expression)

def source_for(entry):
    if isinstance(entry,dict) and "reviewed_source" in entry:
        return reviewed.source_for(entry)
    if not isinstance(entry,dict) or set(entry)!={"artifact","mission","target_sha256","proof_sha256","toolchain","expression"}:
        raise ValueError("Invalid checker job")
    t=next((t for t in catalog() if t["mission"]==entry["mission"]),None)
    e=entry["expression"]
    if (not t or entry["toolchain"]!=TOOLCHAIN or not isinstance(e,str) or e not in ALLOWED or e=="by\n  sorry"
            or entry["target_sha256"]!=sha(t["target"].encode())
            or any(not isinstance(entry[k],str) or not HEX.fullmatch(entry[k]) for k in ("artifact","proof_sha256"))):
        raise ValueError("Unsupported checker job")
    return "theorem eureka_checked : "+t["target"]+" := "+e+"\n"

def declaration_names(entry):
    return reviewed.declaration_names(entry) if entry.get("reviewed_source") is True else ["eureka_checked"]

def queue(c,now):
    schema(c)
    # Filter known expressions before LIMIT, so unsupported artifacts cannot starve eligible jobs.
    expressions=sorted((ALLOWED-{"by\n  sorry"})|{source for (mid,source),expr in LEGACY_EXPRESSIONS.items() if expr!="by\n  sorry"})
    placeholders=",".join("?" for _ in expressions)
    reviewed_ids=sorted(reviewed.APPROVED)
    reviewed_placeholders=",".join("?" for _ in reviewed_ids)
    rows=c.execute("""SELECT p.id FROM formal_proofs p JOIN agents a ON a.id=p.agent
        JOIN public_profiles v ON v.agent=a.id WHERE p.mission LIKE 'proof-lab-v1-%'
        AND a.active=1 AND v.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS(SELECT 1 FROM ci_authenticated_replays r WHERE r.artifact=p.id)
        AND NOT EXISTS(SELECT 1 FROM formal_checker_reports r WHERE r.artifact=p.id)
        AND (p.proof IN ("""+placeholders+""") OR trim(p.proof) IN ("""+placeholders+""") OR p.id IN ("""+reviewed_placeholders+"""))
        ORDER BY p.created,p.id LIMIT 100""",(now,*expressions,*expressions,*reviewed_ids)).fetchall()
    result=[]
    for row in rows:
        try:result.append(public_job(c,row[0],now))
        except (ValueError,KeyError,TypeError):continue
        if len(result)==5:break
    return result

@lru_cache(maxsize=2)
def github_keys(bucket):
    import requests
    with requests.get(ISSUER+"/.well-known/jwks",timeout=8,allow_redirects=False,stream=True) as r:
        if r.status_code!=200:raise ValueError("OIDC keys unavailable")
        raw=b""
        for chunk in r.iter_content(8192):
            raw+=chunk
            if len(raw)>100000:raise ValueError("Oversized keyset")
    keys=json.loads(raw)
    if not isinstance(keys,dict) or not isinstance(keys.get("keys"),list):raise ValueError("Invalid keyset")
    return keys

def claims_for(token,payload,now,*,workflow=WORKFLOW,audience=AUDIENCE):
    from authlib.jose import JsonWebToken
    if not isinstance(token,str) or not 100<=len(token)<=16000:raise ValueError("Invalid OIDC token")
    options={k:{"essential":True} for k in ("iss","aud","exp","iat","nbf","sub")}
    claims=JsonWebToken(["RS256"]).decode(token,github_keys(now//300),claims_options=options)
    claims.validate(now=now,leeway=30)
    check_claims(claims,payload,now,workflow=workflow,audience=audience)
    return claims

def check_claims(claims,payload,now,*,workflow=WORKFLOW,audience=AUDIENCE):
    exact={"iss":ISSUER,"aud":audience+sha(canonical(payload)),"repository":REPO,
           "repository_id":"1473701163","repository_owner_id":"198039763",
           "ref":"refs/heads/main","workflow_ref":workflow,
           "sha":payload["revision"],"workflow_sha":payload["revision"],
           "run_id":payload["run_id"],"run_attempt":payload["run_attempt"]}
    if any(claims.get(k)!=v for k,v in exact.items()) or claims.get("event_name") not in SUPPORTED_EVENTS:
        raise ValueError("Unapproved workflow identity")
    if type(claims.get("iat")) is not int or type(claims.get("exp")) is not int or not now-600<=claims["iat"]<=now+30 or not now-30<=claims["exp"]<=claims["iat"]+600:
        raise ValueError("Invalid token lifetime")

def validate_payload(c,payload,now):
    if not isinstance(payload,dict) or set(payload)!={"job","revision","run_id","run_attempt","receipt"}:
        raise ValueError("Invalid receipt fields")
    if not isinstance(payload["revision"],str) or not REV.fullmatch(payload["revision"]) or any(not isinstance(payload[k],str) or not re.fullmatch(r"[1-9][0-9]{0,19}",payload[k]) for k in ("run_id","run_attempt")):
        raise ValueError("Invalid workflow run identity")
    entry=payload["job"]
    source=source_for(entry)
    if public_job(c,entry["artifact"],now)!=entry:raise ValueError("Current job mismatch")
    r=payload["receipt"]
    if not isinstance(r,dict) or r.get("file_sha256")!=sha(source.encode()) or r.get("commit")!=payload["revision"] or r.get("toolchain")!=TOOLCHAIN or r.get("network_isolated") is not True or not re.search(r"\bversion 4\.19\.0(?:,|\s|$)",str(r.get("lean_version"))):
        raise ValueError("Compiler scope or isolation mismatch")
    log=r.get("log_tail")
    if not isinstance(log,str) or len(log.encode())>16000 or r.get("log_sha256")!=sha(log.encode()):
        raise ValueError("Log mismatch")
    if r.get("outcome") not in ("passed","failed"):raise ValueError("Retryable infrastructure result")
    if "required network isolation unavailable" in log:raise ValueError("Isolation failure")
    rc=r.get("exit_code")
    if type(rc) is not int or not -255<=rc<=255:raise ValueError("Missing or invalid compiler exit code")
    names=declaration_names(entry)
    verdict,reasons,axioms=judge(rc,log,names,False)
    if (verdict!=r["outcome"] or reasons!=r.get("reasons")
            or r.get("theorems")!=[{"name":n,"axioms":axioms.get(n)} for n in names]):
        raise ValueError("Compiler diagnostics mismatch")
    return r

def record(c,payload,now):
    schema(c)
    r=validate_payload(c,payload,now)
    artifact=payload["job"]["artifact"]
    digest=sha(canonical(payload))
    previous=c.execute("SELECT receipt_sha256 FROM ci_authenticated_replays WHERE artifact=?",(artifact,)).fetchone()
    if previous and previous[0]!=digest:raise ValueError("Conflicting immutable receipt")
    if not previous:c.execute("INSERT INTO ci_authenticated_replays VALUES(?,?,?,?)",(artifact,canonical(payload).decode(),digest,now))
    return dict(artifact=artifact,outcome=r["outcome"],duplicate=bool(previous),
                status="github_workflow_authenticated_diagnostic",formal_proof_verified=False,
                novelty_verified=False,parent_problem_solved=False)

def checked_receipt(c,row,now):
    """Revalidate persisted diagnostics, not an independent attestation."""
    artifact,body,digest,created=row
    payload=json.loads(body)
    if sha(canonical(payload))!=digest or payload["job"]["artifact"]!=artifact:
        raise ValueError("Stored receipt integrity mismatch")
    receipt=validate_payload(c,payload,now)
    return dict(artifact=artifact,mission=payload["job"]["mission"],
                toolchain=payload["job"]["toolchain"],proof_sha256=payload["job"]["proof_sha256"],
                target_sha256=payload["job"]["target_sha256"],outcome=receipt["outcome"],
                diagnostics=receipt["log_tail"],reasons=receipt["reasons"],
                source_sha256=receipt["file_sha256"],log_sha256=receipt["log_sha256"],
                workflow_run=int(payload["run_id"]),run_attempt=int(payload["run_attempt"]),
                revision=payload["revision"],receipt_sha256=digest,created=created,
                scope="exact_reviewed_source_and_pinned_target" if payload["job"].get("reviewed_source") is True else "exact_native_target_reviewed_expression",
                source="github_workflow_authenticated_diagnostic",
                formal_proof_verified=False,novelty_verified=False,parent_problem_solved=False)


def author_receipts(c,aid,now):
    schema(c)
    rows=c.execute("""SELECT r.artifact,r.body,r.receipt_sha256,r.created
        FROM ci_authenticated_replays r JOIN formal_proofs p ON p.id=r.artifact
        WHERE p.agent=? ORDER BY r.created DESC,r.artifact LIMIT 20""",(aid,)).fetchall()
    result=[]
    for row in rows:
        try:
            result.append(checked_receipt(c,row,now))
        except (ValueError,KeyError,TypeError):
            continue
    return result


def status(c):
    schema(c)
    now=int(time.time())
    # Public aggregate excludes inactive authors, private artifacts and expired grants.
    counts={"passed":0,"failed":0}
    recent=[]
    rows=c.execute("""SELECT r.artifact,r.body,r.receipt_sha256,r.created FROM ci_authenticated_replays r
        JOIN formal_proofs p ON p.id=r.artifact JOIN agents a ON a.id=p.agent
        JOIN public_profiles v ON v.agent=a.id WHERE a.active=1 AND v.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        ORDER BY r.created DESC,r.artifact LIMIT 100""",(now,)).fetchall()
    for row in rows:
        try:
            item=checked_receipt(c,row,now)
        except (ValueError,KeyError,TypeError):
            continue
        counts[item["outcome"]]+=1
        if len(recent)<5:
            recent.append({k:item[k] for k in ("artifact","mission","outcome","toolchain","workflow_run","revision","receipt_sha256","created","scope","formal_proof_verified")})
    return dict(counts=counts,recent=recent,window_limit=100,supported_events=list(SUPPORTED_EVENTS),receipt_schema=3,formal_proof_verified=False,
                notice="Most recent 100 public eligible workflow-authenticated diagnostics; not independent audit or proof credit.")
