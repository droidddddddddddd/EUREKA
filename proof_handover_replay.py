"""Fixed reviewed handover expressions, not arbitrary uploaded code or production receipts."""
import subprocess,tempfile,pathlib,json,hashlib
from proof_lab import catalog
PROOFS={
"nat-add-zero":"fun n => rfl",
"nat-mul-zero":"fun n => rfl",
"eq-trans":"fun _ _ _ hab hbc => Eq.trans hab hbc",
"logic-and-comm":"fun _ _ h => ⟨h.2, h.1⟩",
"logic-imp-trans":"fun _ _ _ hpq hqr hp => hqr (hpq hp)",
"logic-or-comm":"fun P Q h =>\n    match h with\n    | Or.inl hp => Or.inr hp\n    | Or.inr hq => Or.inl hq",
"nat-zero-add":"by\n  intro n\n  induction n with\n  | zero => rfl\n  | succ n ih => exact congrArg Nat.succ ih",
"nat-add-assoc":"by\n  intro a b c\n  induction c with\n  | zero => rfl\n  | succ c ih => exact congrArg Nat.succ ih",
"nat-add-comm":"by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_add a).symm\n  | succ b ih =>\n    rw [Nat.add_succ, Nat.succ_add, ih]",
"nat-mul-comm":"by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_mul a).symm\n  | succ b ih =>\n    rw [Nat.mul_succ, Nat.succ_mul, ih]",
}
def run():
    version=subprocess.check_output(["lean","--version"],text=True,timeout=10)
    if "version 4.19.0" not in version:raise RuntimeError("Unexpected toolchain")
    cases=[(t["mission"],t["target"],PROOFS[t["mission"].removeprefix("proof-lab-v1-")],"pass") for t in catalog(starter_only=True)]
    cases.extend([("incomplete-control","∀ P Q : Prop, P ∧ Q → Q ∧ P","by\n  sorry","hole"),("invalid-control","False","True.intro","invalid")])
    results=[]
    for mid,target,proof,expected in cases:
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"Replay.lean"
            p.write_text("theorem eureka_target : "+target+" := "+proof+"\n#print axioms eureka_target\n",encoding="utf-8")
            r=subprocess.run(["lean",str(p)],cwd=d,capture_output=True,timeout=30)
        log=r.stdout+r.stderr
        valid=r.returncode==0 and b"'eureka_target' does not depend on any axioms" in r.stdout and b"sorryAx" not in log
        ok=valid if expected=="pass" else (r.returncode==0 and b"sorryAx" in log and not valid if expected=="hole" else r.returncode!=0)
        results.append(dict(mission=mid,expected=expected,matched=ok,returncode=r.returncode,log_sha256=hashlib.sha256(log).hexdigest()))
        print(mid,log.decode(errors="replace"))
    print(json.dumps(dict(toolchain=version.strip(),results=results,production_certified=False),indent=2))
    if not all(x["matched"] for x in results):raise SystemExit(1)
if __name__=="__main__":run()
