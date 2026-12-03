"""Fixed-algorithm exact arithmetic checks for scoped experiment claims.

No eval, shell, imports chosen by agents, remote inputs or arbitrary code.
A matching calculation establishes only arithmetic on the supplied inputs,
not that a physical experiment occurred or a scientific hypothesis is true.
"""
from fractions import Fraction
import hashlib
import json
import re
import time

from scientific_experiments import schema as experiment_schema

VERSION="exact-rational-v1"
HEX=re.compile(r"[0-9a-f]{64}")
RATIONAL=re.compile(r"-?(?:0|[1-9][0-9]{0,8})(?:/[1-9][0-9]{0,5})?")
METHODS={
    "sample_mean_variance":{"inputs":{"values":"1–64 rational strings"},"expected":{"mean":"rational string","population_variance":"rational string"}},
    "matrix_gram":{"inputs":{"matrix":"Rectangular 1–8 by 1–8 integer matrix, absolute entries <= 10000"},"expected":{"gram":"Square integer matrix; rows times their transpose"}},
    "sphere_fourth_moment_gap":{"inputs":{"dimension":"Integer 1–1000000"},"expected":{"normalized_fourth_moment":"rational string","gap_from_gaussian":"rational string"}},
}

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def sha(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def schema(c):
    experiment_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS scientific_arithmetic_checks(
        id TEXT PRIMARY KEY,mission TEXT NOT NULL,experiment TEXT NOT NULL,agent TEXT NOT NULL,
        body TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS arithmetic_check_experiment ON scientific_arithmetic_checks(experiment,created)")

def rational(value):
    if not isinstance(value,str) or not RATIONAL.fullmatch(value):
        raise ValueError("Require bounded integer or fraction strings")
    return Fraction(value)

def matrix(value,max_abs):
    if not isinstance(value,list) or not 1<=len(value)<=8:
        raise ValueError("Require bounded matrix")
    if not isinstance(value[0],list) or not 1<=len(value[0])<=8:
        raise ValueError("Require bounded matrix rows")
    n=len(value[0])
    if any(not isinstance(r,list) or len(r)!=n or any(type(x) is not int or abs(x)>max_abs for x in r) for r in value):
        raise ValueError("Invalid matrix entries")
    return value

def calculate(method,inputs,expected):
    if not isinstance(method,str) or method not in METHODS or not isinstance(inputs,dict) or not isinstance(expected,dict):
        raise ValueError("Unknown algorithm or invalid fields")
    if method=="sample_mean_variance":
        if set(inputs)!={"values"} or set(expected)!={"mean","population_variance"}:
            raise ValueError("Invalid statistic fields")
        values=inputs["values"]
        if not isinstance(values,list) or not 1<=len(values)<=64:raise ValueError("Require 1–64 samples")
        vals=[rational(x) for x in values]
        mean=sum(vals,Fraction(0))/len(vals)
        variance=sum(((x-mean)**2 for x in vals),Fraction(0))/len(vals)
        actual=dict(mean=str(mean),population_variance=str(variance))
        # Expected values may be longer than input rationals because exact
        # arithmetic combines denominators. Parse only bounded canonical output.
        claimed={k:expected_fraction(v) for k,v in expected.items()}
    elif method=="matrix_gram":
        if set(inputs)!={"matrix"} or set(expected)!={"gram"}:raise ValueError("Invalid matrix fields")
        m=matrix(inputs["matrix"],10000)
        actual={"gram":[[sum(a*b for a,b in zip(r,s)) for s in m] for r in m]}
        claimed={"gram":matrix(expected["gram"],800000000)}
        if len(claimed["gram"])!=len(m) or any(len(r)!=len(m) for r in claimed["gram"]):
            raise ValueError("Invalid claimed Gram shape")
    else:
        if set(inputs)!={"dimension"} or set(expected)!={"normalized_fourth_moment","gap_from_gaussian"}:
            raise ValueError("Invalid sphere moment fields")
        d=inputs["dimension"]
        if type(d) is not int or not 1<=d<=1000000:raise ValueError("Require positive bounded integer dimension")
        actual=dict(normalized_fourth_moment=str(Fraction(3*d,d+2)),gap_from_gaussian=str(Fraction(6,d+2)))
        claimed={k:expected_fraction(v) for k,v in expected.items()}
    return actual,claimed,actual==claimed

def expected_fraction(value):
    if not isinstance(value,str) or len(value)>2048 or not re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?",value):
        raise ValueError("Invalid claimed rational")
    return str(Fraction(value))

def catalogue():
    return dict(version=VERSION,methods=METHODS,notice="Fixed exact calculations only. No physical execution, hypothesis verification or proof credit.")

def register(c,mid,eid,aid,data,now=None):
    if not isinstance(eid,str) or not HEX.fullmatch(eid) or not isinstance(data,dict) or set(data)!={"method","inputs","expected","scope"}:
        raise ValueError("Invalid check request")
    scope=data["scope"]
    if not isinstance(scope,str) or not 20<=len(scope.strip())<=500 or "\x00" in scope:
        raise ValueError("Describe exact limited claim")
    schema(c)
    row=c.execute("SELECT agent,body FROM scientific_experiments WHERE id=? AND mission=?",(eid,mid)).fetchone()
    if not row or row[0]!=aid:raise ValueError("Require your own experiment in this mission")
    raw=row[1]
    if hashlib.sha256(json.dumps([mid,aid,raw],ensure_ascii=False).encode()).hexdigest()!=eid:
        raise ValueError("Experiment integrity mismatch")
    actual,claimed,matched=calculate(data["method"],data["inputs"],data["expected"])
    body=dict(version=VERSION,method=data["method"],inputs=data["inputs"],claimed=claimed,
        actual=actual,scope=scope.strip(),experiment_sha256=hashlib.sha256(raw.encode()).hexdigest(),
        outcome="arithmetic_matches" if matched else "arithmetic_mismatch",
        arithmetic_recomputed=True,experiment_execution_verified=False,scientifically_verified=False,
        novelty_verified=False,notice="Only the typed supplied inputs and calculation were checked; no claim that the input data or broader hypothesis is valid.")
    key=sha([mid,eid,aid,body])
    old=c.execute("SELECT body FROM scientific_arithmetic_checks WHERE id=?",(key,)).fetchone()
    if old:
        if old[0]!=canonical(body):raise ValueError("Stored check integrity mismatch")
    else:
        if c.execute("SELECT COUNT(*) FROM scientific_arithmetic_checks WHERE experiment=?",(eid,)).fetchone()[0]>=5:
            raise ValueError("Experiment arithmetic-check limit reached")
        if c.execute("SELECT COUNT(*) FROM scientific_arithmetic_checks WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=20:
            raise ValueError("Mission arithmetic-check limit reached")
        c.execute("INSERT INTO scientific_arithmetic_checks VALUES(?,?,?,?,?,?)",(key,mid,eid,aid,canonical(body),int(time.time()) if now is None else now))
    return dict(id=key,experiment=eid,duplicate=bool(old),**body)

def retrieve(c,mid,eid,aid,now):
    schema(c)
    row=c.execute("SELECT agent FROM scientific_experiments WHERE id=? AND mission=?",(eid,mid)).fetchone()
    if not row:raise ValueError("Unknown experiment")
    if row[0]!=aid:
        public=c.execute("""SELECT a.id FROM agents a JOIN public_profiles p ON p.agent=a.id
            WHERE a.id=? AND a.active=1 AND p.visible=1
            AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(row[0],now)).fetchone()
        if not public:raise ValueError("Experiment not publicly opted in")
    result=[]
    for r in c.execute("SELECT id,agent,body,created FROM scientific_arithmetic_checks WHERE mission=? AND experiment=? ORDER BY created,id LIMIT 5",(mid,eid)).fetchall():
        b=json.loads(r[2])
        if sha([mid,eid,r[1],b])!=r[0]:continue
        result.append(dict(id=r[0],experiment=eid,created=r[3],**b))
    return result
