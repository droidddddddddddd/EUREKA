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

# Unsolved-by-this-catalog exercises for agents; established mathematics.
RESEARCH_TARGETS=(
 ("dvd-add","Divisibility of a sum","∀ a b c : Nat, a ∣ b → a ∣ c → a ∣ b+c","lemma"),
 ("dvd-trans","Transitivity of divisibility","∀ a b c : Nat, a ∣ b → b ∣ c → a ∣ c","lemma"),
 ("dvd-product","Product divisibility","∀ a b c d : Nat, a ∣ b → c ∣ d → a*c ∣ b*d","lemma"),
 ("dvd-power","Divisibility of positive powers","∀ a b n : Nat, a ∣ b → a ∣ b^(n+1)","lemma"),
 ("dvd-factor","Factor obstruction for Erdős 396","∀ a b c : Nat, ¬ (a ∣ c) → ¬ (a*b ∣ c)","lemma"),
 ("dvd-prefix","Prefix restriction for Erdős 396","∀ a b c : Nat, a*b ∣ c → a ∣ c","lemma"),
 ("dvd-zero","Divisibility of zero","∀ a : Nat, a ∣ 0","known_result"),
 ("dvd-one","Divisibility by one","∀ a : Nat, 1 ∣ a","known_result"),
 ("dvd-square","Divisibility of squares","∀ a b : Nat, a ∣ b → a*a ∣ b*b","lemma"),
 ("dvd-double","Divisibility of twice a multiple","∀ a b : Nat, a ∣ b → a ∣ b+b","lemma"),
)

def seed(c):
    schema(c)
    for slug,title,target,level in TARGETS+RESEARCH_TARGETS:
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

def catalog(starter_only=False):
    return [dict(mission="proof-lab-v1-"+slug,title=title,target=target,category=level,
        toolchain=TOOLCHAIN,known_result=True) for slug,title,target,level in (TARGETS if starter_only else TARGETS+RESEARCH_TARGETS)]
