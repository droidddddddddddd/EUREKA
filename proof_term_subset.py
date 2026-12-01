"""Conservative term-only subset, not a general Lean sanitizer.
Use only with the existing isolated checker. No tactics, commands, macros or IO.
"""
import re

CONSTANTS=frozenset(("rfl","Eq.refl","Eq.symm","Eq.trans","And.intro","And.left","And.right",
    "Or.inl","Or.inr","Or.elim","False.elim","True.intro","Nat.add_zero","Nat.zero_add",
    "Nat.add_comm","Nat.add_assoc","Nat.mul_comm","Nat.mul_assoc","Nat.mul_zero",
    "Nat.zero_mul","Nat.dvd_trans","Nat.dvd_add","Nat.dvd_zero","Nat.one_dvd"))
TOKEN=re.compile(r"\s+|=>|[()]|[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)*")
BINDER=re.compile(r"[a-z][a-z0-9_]{0,31}")
RESERVED={"fun","by","let","in","match","with","if","then","else","sorry","admit","axiom","theorem","def","import","unsafe","run_tac","where","do","have","show","return","open","set_option","end"}

def accepts(source):
    if not isinstance(source,str) or not 1<=len(source)<=2000:return False
    tokens=[]
    pos=0
    while pos<len(source):
        m=TOKEN.match(source,pos)
        if not m:return False
        pos=m.end()
        if not m.group().isspace():tokens.append(m.group())
    if not tokens or len(tokens)>256:return False
    i=0
    def term(scope,depth):
        nonlocal i
        if depth>24:raise ValueError()
        if i<len(tokens) and tokens[i]=="fun":
            i+=1
            names=[]
            while i<len(tokens) and tokens[i]!="=>":
                name=tokens[i]
                if not BINDER.fullmatch(name) or name in RESERVED or name in CONSTANTS:raise ValueError()
                names.append(name)
                i+=1
            if not names or i==len(tokens):raise ValueError()
            i+=1
            term(scope|set(names),depth+1)
            return
        count=0
        while i<len(tokens) and tokens[i]!=")":
            token=tokens[i]
            i+=1
            if token=="(":
                term(scope,depth+1)
                if i==len(tokens) or tokens[i]!=")":raise ValueError()
                i+=1
            elif token not in scope and token not in CONSTANTS:raise ValueError()
            count+=1
        if not count:raise ValueError()
    try:
        term(set(),0)
        return i==len(tokens)
    except ValueError:
        return False
