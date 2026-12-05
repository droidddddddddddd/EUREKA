"""Bounded Mathlib worker; compile and publish on separate hosted runners."""
import argparse,json,os,sys,tempfile,time,urllib.parse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import research_mathlib_ci as m
from automatic_ci_checker import sha,canonical
from tools.automatic_checker_client import request
from tools.automatic_research_lean_client import identity,validate_result as common_validate
from tools.mathlib_research_container import run as controls,library_path,args_for,run_bounded,TIME_LIMIT
from tools.lean_pr_check import judge

BASE="https://eureka-labs.onrender.com/api/proof-lab/mathlib-checker/"
LIMIT=2
MAX_BATCH=400000

def readiness():
    for attempt in range(10):
        try:
            state=request(BASE+"status")
            if state.get("schema_version")==1 and state.get("resource_feedback_supported") is True and type(state.get("enabled")) is bool:return state["enabled"]
        except (OSError,ValueError,AttributeError):pass
        if attempt<9:time.sleep(10)
    raise ValueError("Mathlib server contract unavailable")

def jobs():
    if not readiness():return []
    batch=request(BASE+"jobs?limit="+str(LIMIT))
    if batch.get("enabled") is not True or batch.get("schema_version")!=1:
        raise ValueError("Queue changed")
    rows=batch["jobs"]
    if not isinstance(rows,list) or len(rows)>LIMIT:raise ValueError("Invalid bounded queue")
    for entry in rows:
        if not isinstance(entry,dict) or set(entry)!={"job","source"}:raise ValueError("Invalid queue entry")
        m.validate_job(entry["job"],entry["source"])
    return rows

def validate_result(row):
    m.validate_envelope(row)
    j=row["job"];r=row["receipt"]
    if not isinstance(j,dict) or set(j)!=set(m.JOB) or j["mathlib_revision"]!=m.MATHLIB_REVISION:
        raise ValueError("Invalid dependency metadata")
    if not isinstance(r,dict) or r.get("mathlib_revision")!=m.MATHLIB_REVISION or r.get("dependency_lock_sha256")!=m.LOCK_SHA:
        raise ValueError("Invalid dependency receipt")
    stripped=dict(row,job={k:v for k,v in j.items() if k!="mathlib_revision"},
        receipt={k:v for k,v in r.items() if k not in ("mathlib_revision","dependency_lock_sha256")})
    common_validate(stripped,expected_toolchain=m.TOOLCHAIN)
    if j==m.JOB:m.validate_calibration(row)

def checked(toolchain,root,path,j,source):
    compiled=m.validate_job(j,source)
    toolchain=toolchain.resolve(strict=True);root=root.resolve(strict=True)
    if sha((root/"lake-manifest.json").read_bytes())!=m.LOCK_SHA:raise ValueError("Lock mismatch")
    lean_path=library_path(root,path,toolchain)
    builder=lambda name,tc,src,cmd:args_for(root,lean_path,name,tc,src,cmd)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"Check.lean";p.write_bytes(compiled.encode());p.chmod(0o444)
        state,rc,log=run_bounded(toolchain,p,["/lean/bin/lean","/proof.lean"],args_builder=builder,time_limit=TIME_LIMIT)
    if state in ("timeout","output_limit") and rc is None:
        outcome,reasons,axioms="resource_limited",[state],{}
    elif state=="completed" and rc in (137,143):
        outcome,reasons,axioms="resource_limited",["process_terminated"],{}
    elif state!="completed" or rc is None or rc in (125,126,127,137,143):
        return None
    else:
        outcome,reasons,axioms=judge(rc,log,j["declarations"],False)
    r=dict(source_sha256=j["source_sha256"],compiled_source_sha256=sha(compiled.encode()),toolchain=m.TOOLCHAIN,
        mathlib_revision=m.MATHLIB_REVISION,dependency_lock_sha256=m.LOCK_SHA,image=m.IMAGE,exit_code=rc,
        log=log,log_sha256=sha(log.encode()),outcome=outcome,reasons=reasons,
        theorems=[] if outcome=="resource_limited" else [dict(name=n,axioms=axioms.get(n)) for n in j["declarations"]],
        formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
    m.validate_receipt(j,source,r)
    return r

def compile_batch(toolchain,root,path,out,calibrate=False):
    if os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN") or os.getenv("ACTIONS_ID_TOKEN_REQUEST_URL"):
        raise ValueError("Compiler cannot hold identity credentials")
    rows=[dict(job=m.JOB,source=m.SOURCE)] if calibrate else jobs()
    results=[]
    if rows:
        canary=controls(toolchain,root,path,identity()["revision"])
        if not canary["isolation_probe_passed"] or not canary["results"] or any(r["outcome"]!=r["expected"] for r in canary["results"]):
            raise ValueError("Mathlib isolation or mathematical controls failed")
        for entry in rows:
            j=entry["job"];receipt=checked(toolchain,root,path,j,entry["source"])
            if receipt is None:
                if calibrate:raise ValueError("Calibration resource or infrastructure failure")
                print("Deferred",j["package"],flush=True)
                continue
            row=dict(job=j,receipt=receipt,**identity())
            validate_result(row)
            results.append(row)
            print(j["package"],receipt["outcome"],flush=True)
    raw=canonical(results)
    if len(raw)>MAX_BATCH:raise ValueError("Oversized result")
    out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw)

def publish(path):
    if path.stat().st_size>MAX_BATCH:raise ValueError("Oversized result")
    rows=json.loads(path.read_bytes())
    if not isinstance(rows,list) or len(rows)>LIMIT:raise ValueError("Invalid batch")
    if not rows:
        print("No Mathlib receipts to publish")
        return
    seen=set()
    for row in rows:
        validate_result(row)
        key=row["job"]["package"]
        if key in seen:raise ValueError("Duplicate package")
        seen.add(key)
    calibration=len(rows)==1 and rows[0]["job"]==m.JOB
    if not calibration and any(row["job"]==m.JOB for row in rows):raise ValueError("Mixed calibration batch")
    if calibration:
        m.validate_calibration(rows[0])
        if request(BASE+"calibration").get("calibration_only") is not True:raise ValueError("Calibration intake unavailable")
    elif not readiness():raise ValueError("Mathlib intake disabled before publishing")
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"];parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!="https" or not parsed.hostname or not parsed.hostname.endswith(".actions.githubusercontent.com") or parsed.username or parsed.password:
        raise ValueError("Unexpected identity endpoint")
    for row in rows:
        audience=(m.CAL_AUDIENCE if calibration else m.AUDIENCE)+sha(canonical(row))
        token=request(url+("&" if parsed.query else "?")+urllib.parse.urlencode({"audience":audience}),
            {"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})["value"]
        result=request(BASE+("calibration" if calibration else "receipt"),
            {"Authorization":"Bearer "+token,"Content-Type":"application/json"},canonical(row))
        expected="calibration_authenticated" if calibration else "workflow_authenticated_mathlib_diagnostic"
        if result.get("status")!=expected or result.get("package")!=row["job"]["package"] or result.get("receipt_sha256")!=sha(canonical(row)) or result.get("outcome")!=row["receipt"]["outcome"] or result.get("calibration_only") is not calibration:
            raise ValueError("Receipt acknowledgement mismatch")
        print(expected,row["receipt"]["outcome"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["ready","compile","calibrate","publish"])
    p.add_argument("--toolchain",type=Path)
    p.add_argument("--mathlib",type=Path)
    p.add_argument("--lean-path",type=Path)
    p.add_argument("--file",type=Path)
    a=p.parse_args()
    if a.mode=="ready":
        mode="calibrate" if os.environ.get("GITHUB_EVENT_NAME")=="push" else "compile" if jobs() else "empty"
        print("mode="+mode)
    elif a.mode=="publish":publish(a.file)
    else:compile_batch(a.toolchain,a.mathlib,a.lean_path.read_text(),a.file,calibrate=a.mode=="calibrate")
