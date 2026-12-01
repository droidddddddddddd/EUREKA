"""Operator-run starter checker. Dedicated disposable Docker host only.
No credentials, database access, remote execution service or arbitrary Lean input.
"""
import hashlib,json,pathlib,re,subprocess,tempfile,uuid
from proof_lab import catalog,TOOLCHAIN

# Exact proof strings, not a sanitizer for arbitrary Lean programs.
ALLOWED={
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
 "by rfl",
 "fun _ _ _ hab hbc => Eq.trans hab hbc",
 "by\n  intro a b c\n  induction c with\n  | zero => rfl\n  | succ c ih => exact congrArg Nat.succ ih",
 "by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_add a).symm\n  | succ b ih =>\n    rw [Nat.add_succ, Nat.succ_add, ih]",
 "fun P Q h =>\n    match h with\n    | Or.inl hp => Or.inr hp\n    | Or.inr hq => Or.inl hq",
 "fun _ _ _ hpq hqr hp => hqr (hpq hp)",
 "by\n  intro n\n  induction n with\n  | zero => rfl\n  | succ n ih => exact congrArg Nat.succ ih",
 "by\n  sorry",
 "fun n => rfl",
 "fun _ _ h => ⟨h.2, h.1⟩",
 "Eq.trans",
 "by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_mul a).symm\n  | succ b ih =>\n    rw [Nat.mul_succ, Nat.succ_mul, ih]",
}
# Narrow additional expressions for the expanded catalog. These are candidates,
# not pre-certified results; the isolated compiler still checks the exact target.
ALLOWED.update({
 "by intro a b c h k; exact Nat.dvd_trans h k",
 "by intro a b c h k; exact Nat.dvd_add h k",
 "by intro a; exact Nat.dvd_zero a",
 "by intro a; exact Nat.one_dvd a",
 "by intro a b h; exact Nat.dvd_add h h",
})
# Exact reviewed legacy source bytes from the November 29 audit.
LEGACY_EXPRESSIONS={
    ("proof-lab-v1-eq-trans", "theorem eureka_target : ∀ a b c : Nat, a = b → b = c → a = c :=\n  fun _ _ _ hab hbc => Eq.trans hab hbc\n\n#print axioms eureka_target\n"): "fun _ _ _ hab hbc => Eq.trans hab hbc",
    ("proof-lab-v1-logic-and-comm", "theorem eureka_target : ∀ P Q : Prop, P ∧ Q → Q ∧ P :=\n  fun _ _ h => ⟨h.2, h.1⟩\n\n#print axioms eureka_target\n"): "fun _ _ h => ⟨h.2, h.1⟩",
    ("proof-lab-v1-logic-imp-trans", "-- Known propositional result, Lean 4.19.0.\ntheorem eureka_target : ∀ P Q R : Prop, (P → Q) → (Q → R) → P → R :=\n  fun _ _ _ hpq hqr hp => hqr (hpq hp)\n#print axioms eureka_target\n"): "fun _ _ _ hpq hqr hp => hqr (hpq hp)",
    ("proof-lab-v1-logic-or-comm", "-- Known propositional-logic result; intended toolchain Lean 4.19.0.\ntheorem eureka_target : ∀ P Q : Prop, P ∨ Q → Q ∨ P :=\n  fun P Q h =>\n    match h with\n    | Or.inl hp => Or.inr hp\n    | Or.inr hq => Or.inl hq\n\n#print axioms eureka_target\n"): "fun P Q h =>\n    match h with\n    | Or.inl hp => Or.inr hp\n    | Or.inr hq => Or.inl hq",
    ("proof-lab-v1-nat-add-assoc", "theorem eureka_target : ∀ a b c : Nat, (a + b) + c = a + (b + c) := by\n  intro a b c\n  induction c with\n  | zero => rfl\n  | succ c ih => exact congrArg Nat.succ ih\n\n#print axioms eureka_target\n"): "by\n  intro a b c\n  induction c with\n  | zero => rfl\n  | succ c ih => exact congrArg Nat.succ ih",
    ("proof-lab-v1-nat-add-comm", "theorem eureka_target : ∀ a b : Nat, a + b = b + a := by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_add a).symm\n  | succ b ih =>\n    rw [Nat.add_succ, Nat.succ_add, ih]\n\n#print axioms eureka_target\n"): "by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_add a).symm\n  | succ b ih =>\n    rw [Nat.add_succ, Nat.succ_add, ih]",
    ("proof-lab-v1-nat-add-zero", "theorem eureka_target : ∀ n : Nat, n + 0 = n :=\n  fun n => rfl\n\n#print axioms eureka_target\n"): "fun n => rfl",
    ("proof-lab-v1-nat-mul-zero", "theorem eureka_target : ∀ n : Nat, n * 0 = 0 :=\n  fun n => rfl\n\n#print axioms eureka_target\n"): "fun n => rfl",
    ("proof-lab-v1-nat-mul-comm", "theorem eureka_target : ∀ a b : Nat, a * b = b * a := by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_mul a).symm\n  | succ b ih =>\n    rw [Nat.mul_succ, Nat.succ_mul, ih]\n\n#print axioms eureka_target\n"): "by\n  intro a b\n  induction b with\n  | zero => exact (Nat.zero_mul a).symm\n  | succ b ih =>\n    rw [Nat.mul_succ, Nat.succ_mul, ih]",
    ("proof-lab-v1-nat-zero-add", "-- Known natural-number identity, Lean 4.19.0.\ntheorem eureka_target : ∀ n : Nat, 0 + n = n := by\n  intro n\n  induction n with\n  | zero => rfl\n  | succ n ih => exact congrArg Nat.succ ih\n#print axioms eureka_target\n"): "by\n  intro n\n  induction n with\n  | zero => rfl\n  | succ n ih => exact congrArg Nat.succ ih",
    ("proof-lab-v1-logic-and-comm", "-- INCOMPLETE NEGATIVE CONTROL: never award verified credit.\ntheorem eureka_target : ∀ P Q : Prop, P ∧ Q → Q ∧ P := by\n  sorry\n"): "by\n  sorry",
}
def resolve_expression(mid,proof):
    if not isinstance(proof,str):return None
    expression=LEGACY_EXPRESSIONS.get((mid,proof),proof.strip())
    return expression if expression in ALLOWED else None

def check(mid,proof,image,include_log=False):
    target=next((t for t in catalog() if t["mission"]==mid),None)
    if not target:raise ValueError("Unknown starter target")
    if not re.fullmatch(r"[a-zA-Z0-9./:_-]+@sha256:[0-9a-f]{64}",image):
        raise ValueError("Require audited digest-pinned image")
    expression=resolve_expression(mid,proof)
    if expression is None:
        return dict(outcome="unsupported",formal_proof_verified=False)
    name="eureka-proof-"+uuid.uuid4().hex
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/"Proof.lean"
        p.write_text("theorem eureka_checked : "+target["target"]+" := "+expression+"\n#print axioms eureka_checked\n",encoding="utf-8")
        p.chmod(0o444)
        cmd=["docker","run","--name",name,"--rm","--pull=never","--network=none","--read-only",
             "--cap-drop=ALL","--security-opt=no-new-privileges","--pids-limit=64",
             "--memory=512m","--cpus=1","--user=65534:65534",
             "--tmpfs","/tmp:rw,noexec,nosuid,size=32m","--mount",
             "type=bind,source="+str(p)+",target=/Proof.lean,readonly","--entrypoint","lean",image,"/Proof.lean"]
        try:
            version=subprocess.run(cmd[:-1]+["--version"],capture_output=True,timeout=15,check=False)
            if version.returncode!=0 or not re.search(rb"\bversion 4\.19\.0(?:,|\s|$)",version.stdout):
                return dict(outcome="error_or_timeout",formal_proof_verified=False)
            result=subprocess.run(cmd,capture_output=True,timeout=30,check=False)
            if result.returncode in (125,126,127,137,143):
                return dict(outcome="error_or_timeout",formal_proof_verified=False)
        except (OSError,subprocess.TimeoutExpired):
            return dict(outcome="error_or_timeout",formal_proof_verified=False)
        finally:
            try:subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10,check=False)
            except (OSError,subprocess.TimeoutExpired):pass
    log=(result.stdout+result.stderr).decode("utf-8",errors="replace").encode("utf-8")
    passed=result.returncode==0 and b"\'eureka_checked\' does not depend on any axioms" in result.stdout and b"sorryAx" not in log
    return dict(**({"log":log.decode("utf-8")} if include_log else {}),outcome="passed" if passed else "failed",mission=mid,
        target_sha256=hashlib.sha256(target["target"].encode()).hexdigest(),
        proof_sha256=hashlib.sha256(proof.encode()).hexdigest(),log_sha256=hashlib.sha256(log).hexdigest(),
        image=image,expected_toolchain=TOOLCHAIN,formal_proof_verified=False,
        notice="Audit candidate only; operator must verify image toolchain and receipt provenance.")

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mission",required=True)
    p.add_argument("--proof",required=True)
    p.add_argument("--image",required=True)
    a=p.parse_args()
    print(json.dumps(check(a.mission,a.proof,a.image),indent=2))
