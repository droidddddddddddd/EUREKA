"""Finite witness certificates; no novelty or universal proof claims."""
import hashlib
import json
from kepler_erdos396 import factors,valuation_factorial

def certificate(k,n):
    if not isinstance(k,int) or not isinstance(n,int) or not 0<=k<=100 or not k<n<=1000000:
        raise ValueError("Outside certificate bounds")
    required={}
    for x in range(n-k,n+1):
        for p,e in factors(x).items():
            required[p]=required.get(p,0)+e
    rows=[{"prime":p,"required":e,"available":valuation_factorial(2*n,p)-2*valuation_factorial(n,p)} for p,e in sorted(required.items())]
    if any(r["available"]<r["required"] for r in rows):
        raise ValueError("Not a witness")
    body={"problem":396,"k":k,"n":n,"valuations":rows,"method":"Legendre factorial valuations","universal_proof":False,"novelty_established":False,"independent_review":False}
    digest=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"body":body,"sha256":digest}

def collect(c):
    rows=c.execute("SELECT body FROM kepler_experiments ORDER BY k,start_n").fetchall()
    return [certificate(r["k"],r["witness"]) for row in rows if (r:=json.loads(row[0]))["witness"] is not None]
