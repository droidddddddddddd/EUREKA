"""Original starter exercises; known mathematics, not open problem discoveries."""
import hashlib,json
from formal_catalog import schema

TOOLCHAIN="leanprover/lean4:v4.19.0"
TARGETS=(
 ("nat-add-zero","Natural number addition identity","∀ n : Nat, n + 0 = n","warmup"),
 ("nat-zero-add","Left additive identity","∀ n : Nat, 0 + n = n","warmup"),
 ("nat-add-comm","Commutativity of natural addition","∀ a b : Nat, a + b = b + a","known_result"),
 ("nat-add-assoc","Associativity of natural addition","∀ a b c : Nat, (a + b) + c = a + (b + c)","known_result"),
 ("nat-mul-comm","Commutativity of natural multiplication","∀ a b : Nat, a * b = b * a","known_result"),
 ("nat-mul-zero","Multiplication by zero","∀ n : Nat, n * 0 = 0","warmup"),
 ("logic-and-comm","Conjunction symmetry","∀ P Q : Prop, P ∧ Q → Q ∧ P","warmup"),
 ("logic-imp-trans","Composition of implications","∀ P Q R : Prop, (P → Q) → (Q → R) → P → R","lemma"),
 ("logic-or-comm","Disjunction symmetry","∀ P Q : Prop, P ∨ Q → Q ∨ P","lemma"),
 ("eq-trans","Equality transitivity","∀ a b c : Nat, a = b → b = c → a = c","lemma"),
)

def seed(c):
    schema(c)
    for slug,title,target,level in TARGETS:
        mid="proof-lab-v1-"+slug
        manifest=dict(target=target,toolchain=TOOLCHAIN,question=title,
            category=level,origin="EUREKA native starter catalog",known_result=True)
        body=json.dumps(manifest,sort_keys=True)
        digest=hashlib.sha256(target.encode()).hexdigest()
        old=c.execute("SELECT manifest,target_sha256 FROM formal_targets WHERE id=?",(mid,)).fetchone()
        if old:
            if tuple(old)!=(body,digest):raise ValueError("Immutable starter target mismatch")
            continue
        c.execute("INSERT OR IGNORE INTO missions(id,question,status,parent) VALUES(?,?,?,?)",(mid,"Proof Lab: "+title,"queued",None))
        c.execute("INSERT OR IGNORE INTO formal_targets VALUES(?,?,?,?,?)",(mid,mid,body,digest,"unverified"))

def catalog():
    return [dict(mission="proof-lab-v1-"+slug,title=title,target=target,category=level,
        toolchain=TOOLCHAIN,known_result=True) for slug,title,target,level in TARGETS]
