"""CI-only calibration using an in-memory ledger and trusted fixed Lean source."""
import hashlib,json,sqlite3,subprocess,tempfile,pathlib
from formal_catalog import schema
from formal_proofs import enqueue
from formal_checker import job,queue,stage_report,mission_status

def run(revision):
    c=sqlite3.connect(":memory:")
    c.row_factory=sqlite3.Row
    schema(c)
    target="∀ n : Nat, n = n"
    h=hashlib.sha256(target.encode()).hexdigest()
    c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",("calibration","calibration",json.dumps({"target":target,"toolchain":"leanprover/lean4:v4.19.0"}),h,"unverified"))
    proof="by intro n; rfl"
    aid=enqueue(c,"calibration","fixture-agent",proof)["artifact_id"]
    assert queue(c)[0]["artifact"]==aid
    j=job(c,aid)
    assert j["proof"]==proof and j["source"]["target"]==target
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/"Calibration.lean"
        p.write_text("theorem calibration : "+target+" := "+proof+"\n#print axioms calibration\n",encoding="utf-8")
        result=subprocess.run(["lean",str(p)],capture_output=True,timeout=30,check=True)
    assert b"does not depend on any axioms" in result.stdout
    report=dict(artifact=aid,target_sha256=h,toolchain=j["source"]["toolchain"],outcome="passed",log_sha256=hashlib.sha256(result.stdout+result.stderr).hexdigest(),checker_revision=revision)
    assert not stage_report(c,report)["formal_proof_verified"]
    assert not queue(c)
    status=mission_status(c,"calibration")[0]
    assert status["status"]=="awaiting_audit" and not status["novelty_verified"]
    print(json.dumps({"benchmark":"known reflexivity theorem","checker_report":report,"ledger_status":status},indent=2))
    c.close()

if __name__=="__main__":
    import sys
    run(sys.argv[1])
