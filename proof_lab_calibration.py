"""Trusted fixed fixtures only. Not agent submissions or original discoveries."""
import hashlib,json,pathlib,subprocess,tempfile
from proof_lab import catalog
PROOFS=(
 "by intro n; exact Nat.add_zero n",
 "by intro n; exact Nat.zero_add n",
 "by intro a b; exact Nat.add_comm a b",
 "by intro a b c; exact Nat.add_assoc a b c",
 "by intro a b; exact Nat.mul_comm a b",
 "by intro n; exact Nat.mul_zero n",
 "by intro P Q h; exact And.intro h.2 h.1",
 "by intro P Q R f g p; exact g (f p)",
 "by intro P Q h; exact Or.elim h Or.inr Or.inl",
 "by intro a b c h k; exact Eq.trans h k",
)
def run():
    version=subprocess.check_output(["lean","--version"],text=True,timeout=10)
    if "version 4.19.0" not in version:raise RuntimeError("Unexpected Lean version")
    results=[]
    for target,proof in zip(catalog(starter_only=True),PROOFS,strict=True):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"Calibration.lean"
            p.write_text("theorem calibration : "+target["target"]+" := "+proof+"\n#print axioms calibration\n",encoding="utf-8")
            r=subprocess.run(["lean",str(p)],capture_output=True,timeout=30,cwd=d)
        log=r.stdout+r.stderr
        passed=r.returncode==0 and b"does not depend on any axioms" in r.stdout and b"sorryAx" not in log
        results.append(dict(mission=target["mission"],passed=passed,log_sha256=hashlib.sha256(log).hexdigest(),target_sha256=hashlib.sha256(target["target"].encode()).hexdigest(),fixture_only=True))
        if not passed:print(log.decode(errors="replace"))
    print(json.dumps(dict(lean=version.strip(),results=results,agent_submissions=False,novelty_verified=False),indent=2))
    if not all(r["passed"] for r in results):raise SystemExit(1)
if __name__=="__main__":run()
