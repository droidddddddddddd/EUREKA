"""Trusted operator CLI; never runs submitted code or certifies a theorem.
Export jobs to an isolated checker; stage its reports for subsequent audit.
"""
import argparse,json,re,time,hashlib
from engine import connect
from formal_proofs import schema
from formal_catalog import mission_target

def report_schema(c):
    schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS formal_checker_reports(artifact TEXT PRIMARY KEY,report TEXT,created INTEGER)")

def job(c,artifact):
    report_schema(c)
    row=c.execute("SELECT mission,agent,target_sha256,proof FROM formal_proofs WHERE id=?",(artifact,)).fetchone()
    if not row:raise ValueError("Unknown artifact")
    target=mission_target(c,row[0])
    if not target or target["target_sha256"]!=row[2]:raise ValueError("Target mismatch")
    if hashlib.sha256(target["source"]["target"].encode()).hexdigest()!=row[2]:raise ValueError("Target content integrity mismatch")
    expected=hashlib.sha256(json.dumps([row[0],row[1],row[2],row[3]],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    if expected!=artifact:raise ValueError("Artifact integrity mismatch")
    return {"artifact":artifact,"mission":row[0],"target_sha256":row[2],"proof":row[3],"source":target["source"]}

def stage_report(c,report):
    fields={"artifact","target_sha256","toolchain","outcome","log_sha256","checker_revision"}
    if not isinstance(report,dict) or set(report)!=fields or any(not isinstance(v,str) for v in report.values()):raise ValueError("Invalid report")
    for k in ("artifact","target_sha256","log_sha256"):
        if not re.fullmatch("[0-9a-f]{64}",report[k]):raise ValueError("Invalid digest")
    if not re.fullmatch("[0-9a-f]{40}",report["checker_revision"]):raise ValueError("Unpinned checker")
    if report["outcome"] not in ("passed","failed","timeout","error","unsupported"):raise ValueError("Invalid outcome")
    j=job(c,report["artifact"])
    if report["target_sha256"]!=j["target_sha256"] or report["toolchain"]!=j["source"]["toolchain"]:raise ValueError("Report does not match job")
    body=json.dumps(report,sort_keys=True)
    old=c.execute("SELECT report FROM formal_checker_reports WHERE artifact=?",(report["artifact"],)).fetchone()
    if old and old[0]!=body:raise ValueError("Conflicting report; audit required")
    if not old:c.execute("INSERT INTO formal_checker_reports VALUES(?,?,?)",(report["artifact"],body,int(time.time())))
    return {"status":"awaiting_audit","formal_proof_verified":False,"novelty_verified":False}

def queue(c):
    report_schema(c)
    return [dict(r) for r in c.execute("""SELECT p.id AS artifact,p.mission,p.target_sha256,p.created FROM formal_proofs p
        LEFT JOIN formal_checker_reports r ON r.artifact=p.id WHERE r.artifact IS NULL ORDER BY p.created,p.id LIMIT 50""").fetchall()]

def mission_status(c,mid):
    report_schema(c)
    rows=c.execute("""SELECT p.id,p.target_sha256,p.created,r.report FROM formal_proofs p
        LEFT JOIN formal_checker_reports r ON r.artifact=p.id WHERE p.mission=? ORDER BY p.created DESC,p.id LIMIT 50""",(mid,)).fetchall()
    return [{"artifact":r[0],"target_sha256":r[1],"created":r[2],"status":"awaiting_audit" if r[3] else "awaiting_checker","formal_proof_verified":False,"novelty_verified":False} for r in rows]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["queue","export","stage"])
    p.add_argument("value",nargs="?")
    a=p.parse_args()
    with connect() as c:
        if a.action=="queue":result=queue(c)
        elif a.action=="export":result=job(c,a.value)
        else:
            with open(a.value,encoding="utf-8") as f:raw=f.read(32001)
            if len(raw)>32000:raise ValueError("Report too large")
            report_schema(c)
            c.execute("BEGIN IMMEDIATE")
            result=stage_report(c,json.loads(raw))
    print(json.dumps(result,indent=2))
