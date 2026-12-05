"""Bounded worker for explicitly opted-in research source.

Compile in a disposable container on a read-only CI job, then send only
bounded JSON diagnostics to a separate identity-bearing publishing job.
Never print untrusted compiler output to the workflow command channel.
"""
import argparse,json,os,re,sys,time,urllib.parse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from research_lean_ci import AUDIENCE,validate_job,HEX,NAME,TOOLCHAIN,IMAGE,LOG_LIMIT,validate_resource_diagnostic
from automatic_ci_checker import canonical,sha
from tools.automatic_checker_client import request
from tools.research_lean_container import checked,canaries
from tools.lean_pr_check import judge
import research_lean_calibration as calibration

BASE="https://eureka-labs.onrender.com/api/proof-lab/research-checker/"
LIMIT=4
MAX_BATCH=600000
IDENTITY=(("revision","GITHUB_SHA"),("run_id","GITHUB_RUN_ID"),("run_attempt","GITHUB_RUN_ATTEMPT"))

def identity():
    result={k:os.environ[v] for k,v in IDENTITY}
    if not re.fullmatch(r"[0-9a-f]{40}",result["revision"]) or any(not re.fullmatch(r"[1-9][0-9]{0,19}",result[k]) for k in ("run_id","run_attempt")):
        raise ValueError("Invalid workflow identity")
    return result

def readiness():
    # On deployment, wait for the actual matching server contract, not just HTTP 200.
    for attempt in range(10):
        try:
            state=request(BASE+"status")
            if state.get("schema_version")==1 and state.get("resource_feedback_supported") is True and type(state.get("enabled")) is bool:return state["enabled"]
        except (OSError,ValueError,AttributeError):pass
        if attempt<9:time.sleep(10)
    raise ValueError("Research checker server contract unavailable")

def validate_result(row,*,expected_toolchain=TOOLCHAIN):
    if not isinstance(row,dict) or set(row)!={"job","receipt","revision","run_id","run_attempt"} or any(row[k]!=v for k,v in identity().items()):
        raise ValueError("Invalid result envelope")
    j=row["job"]
    if not isinstance(j,dict) or set(j)!={"package","contribution","mission","source_sha256","toolchain","declarations"}:
        raise ValueError("Invalid job metadata")
    for k in ("package","source_sha256"):
        if not isinstance(j[k],str) or not HEX.fullmatch(j[k]):raise ValueError("Invalid job fingerprint")
    for k in ("contribution","mission"):
        if not isinstance(j[k],str) or not 1<=len(j[k])<=128:raise ValueError("Invalid job reference")
    names=j["declarations"]
    if j["toolchain"]!=expected_toolchain or not isinstance(names,list) or not 1<=len(names)<=40 or any(not isinstance(n,str) or len(n)>160 or not NAME.fullmatch(n) for n in names) or len(set(names))!=len(names):
        raise ValueError("Invalid declarations")
    r=row["receipt"]
    fields={"source_sha256","compiled_source_sha256","toolchain","image","exit_code","log","log_sha256","outcome","reasons","theorems","formal_proof_verified","parent_problem_solved","novelty_verified"}
    if not isinstance(r,dict) or set(r)!=fields or r["source_sha256"]!=j["source_sha256"] or r["toolchain"]!=expected_toolchain or r["image"]!=IMAGE or any(r[k] is not False for k in ("formal_proof_verified","parent_problem_solved","novelty_verified")):
        raise ValueError("Invalid receipt metadata")
    if not isinstance(r["compiled_source_sha256"],str) or not HEX.fullmatch(r["compiled_source_sha256"]):raise ValueError("Invalid compiled source digest")
    log=r["log"];rc=r["exit_code"]
    if r["outcome"]=="resource_limited":
        if not isinstance(log,str) or len(log.encode())>LOG_LIMIT*3 or sha(log.encode())!=r["log_sha256"]:
            raise ValueError("Invalid resource diagnostic log or toolchain")
        validate_resource_diagnostic(r)
        return
    if not isinstance(log,str) or len(log.encode())>LOG_LIMIT*3 or sha(log.encode())!=r["log_sha256"] or type(rc) is not int or not -255<=rc<=255 or rc in (125,126,127,137,143) or r["outcome"] not in ("passed","failed"):
        raise ValueError("Invalid diagnostics")
    verdict,reasons,axioms=judge(rc,log,names,False)
    if r["outcome"]!=verdict or r["reasons"]!=reasons or r["theorems"]!=[dict(name=n,axioms=axioms.get(n)) for n in names]:
        raise ValueError("Diagnostic mismatch")

def compile_batch(toolchain,out):
    if os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN") or os.getenv("ACTIONS_ID_TOKEN_REQUEST_URL"):
        raise ValueError("Compiler job must not have identity credentials")
    results=[]
    if readiness():
        batch=request(BASE+"jobs?limit="+str(LIMIT))
        if batch.get("enabled") is not True or batch.get("schema_version")!=1:raise ValueError("Research queue changed")
        jobs=batch["jobs"]
        if not isinstance(jobs,list) or len(jobs)>LIMIT:raise ValueError("Invalid bounded queue")
        if jobs:
            toolchain=toolchain.resolve(strict=True)
            controls=canaries(toolchain)
            if not controls["isolation_probe_passed"] or any(x["outcome"]!=x["expected"] for x in controls["results"]):
                raise ValueError("Container controls failed")
        seen=set()
        for entry in jobs:
            if not isinstance(entry,dict) or set(entry)!={"job","source"}:raise ValueError("Invalid queue entry")
            j,source=entry["job"],entry["source"]
            compiled=validate_job(j,source)
            if j["package"] in seen:raise ValueError("Duplicate package")
            seen.add(j["package"])
            receipt=checked(toolchain,source)
            if receipt["outcome"]=="infrastructure_or_resource_limit":
                reason=receipt.get("reasons")
                rc=receipt.get("exit_code")
                if reason in (["timeout"],["output_limit"]) and rc is None:
                    receipt=dict(receipt,outcome="resource_limited",theorems=[])
                elif reason==["completed"] and rc in (137,143):
                    receipt=dict(receipt,outcome="resource_limited",reasons=["process_terminated"],theorems=[])
            if receipt["outcome"] not in ("passed","failed","resource_limited"):
                print("Deferred",j["package"],flush=True)
                continue
            if receipt["compiled_source_sha256"]!=sha(compiled.encode()):raise ValueError("Compiled source mismatch")
            row=dict(job=j,receipt=receipt,**identity())
            validate_result(row)
            results.append(row)
            print(j["package"],receipt["outcome"],flush=True)
    raw=canonical(results)
    if len(raw)>MAX_BATCH:raise ValueError("Oversized result batch")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(raw)

def compile_calibration(toolchain,out):
    if os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN") or os.getenv("ACTIONS_ID_TOKEN_REQUEST_URL"):
        raise ValueError("Compiler must not have identity credentials")
    toolchain=toolchain.resolve(strict=True)
    controls=canaries(toolchain)
    if not controls["isolation_probe_passed"] or any(x["outcome"]!=x["expected"] for x in controls["results"]):
        raise ValueError("Container controls failed")
    row=dict(job=calibration.JOB,receipt=checked(toolchain,calibration.SOURCE),**identity())
    validate_result(row)
    calibration.validate(row)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(canonical([row]))

def calibration_ready():
    for attempt in range(10):
        try:
            state=request(BASE+"calibration")
            if state.get("calibration_only") is True:return
        except (OSError,ValueError,AttributeError):pass
        if attempt<9:time.sleep(10)
    raise ValueError("Calibration intake not deployed")

def publish(path):
    if path.stat().st_size>MAX_BATCH:raise ValueError("Oversized result batch")
    rows=json.loads(path.read_bytes())
    if not isinstance(rows,list) or len(rows)>LIMIT:raise ValueError("Invalid result batch")
    if not rows:
        print("No research receipts to publish")
        return
    is_calibration=len(rows)==1 and isinstance(rows[0],dict) and rows[0].get("job")==calibration.JOB
    if is_calibration:
        calibration.validate(rows[0])
        calibration_ready()
    elif not readiness():raise ValueError("Research intake disabled before publication")
    seen=set()
    for row in rows:
        validate_result(row)
        key=row["job"]["package"]
        if key in seen:raise ValueError("Duplicate package")
        seen.add(key)
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!="https" or not parsed.hostname or not parsed.hostname.endswith(".actions.githubusercontent.com") or parsed.username or parsed.password:
        raise ValueError("Unexpected identity endpoint")
    for row in rows:
        audience=(calibration.AUDIENCE if is_calibration else AUDIENCE)+sha(canonical(row))
        token=request(url+("&" if parsed.query else "?")+urllib.parse.urlencode({"audience":audience}),
            {"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})["value"]
        result=request(BASE+("calibration" if is_calibration else "receipt"),{"Authorization":"Bearer "+token,"Content-Type":"application/json"},canonical(row))
        if is_calibration:
            if result.get("status")!="calibration_authenticated" or result.get("outcome")!="passed" or result.get("calibration_only") is not True or result.get("receipt_sha256")!=sha(canonical(row)):
                raise ValueError("Unexpected calibration acknowledgement")
            print("Fixed-source calibration authenticated",flush=True)
            continue
        if result.get("package")!=row["job"]["package"] or result.get("outcome")!=row["receipt"]["outcome"] or result.get("status")!="workflow_authenticated_untrusted_source_diagnostic":
            raise ValueError("Unexpected receipt acknowledgement")
        print(row["job"]["package"],row["receipt"]["outcome"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["ready","compile","calibrate","publish"])
    p.add_argument("--file",type=Path)
    p.add_argument("--toolchain",type=Path)
    args=p.parse_args()
    if args.mode=="ready":
        enabled=readiness()
        print("enabled="+("true" if enabled else "false"))
        jobs=request(BASE+"jobs?limit="+str(LIMIT)) if enabled else {"jobs":[]}
        print("has_jobs="+("true" if jobs.get("jobs") else "false"))
    elif args.mode=="compile":compile_batch(args.toolchain,args.file)
    elif args.mode=="calibrate":compile_calibration(args.toolchain,args.file)
    else:publish(args.file)
