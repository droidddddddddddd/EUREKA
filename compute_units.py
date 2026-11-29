"""Fixed, bounded Goldbach and Collatz work units. No remote code execution."""
import hashlib,json,math
def units():
    return [{"id":f"goldbach-v1-{lo}", "start":lo,"end":min(lo+998,20000)} for lo in range(4,20001,1000)]+[{"id":f"collatz16-v1-{lo}","start":lo,"end":lo+1023} for lo in range(0,65536,1024)]
def compute(unit):
    if not isinstance(unit,dict) or not any(unit==allowed for allowed in units()):
        raise ValueError("Unknown or modified work unit")
    if unit["id"].startswith("collatz16-v1-"):return collatz_unit(unit)
    lo,hi=unit["start"],unit["end"]
    prime=bytearray([1])*(hi+1);prime[:2]=b"\x00\x00"
    for p in range(2,math.isqrt(hi)+1):
        if prime[p]:prime[p*p::p]=b"\x00"*(((hi-p*p)//p)+1)
    rows=[]
    for n in range(lo,hi+1,2):
        p=next((p for p in range(2,n//2+1) if prime[p] and prime[n-p]),None)
        rows.append([n,p,None if p is None else n-p])
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":len(rows),"counterexamples":[n for n,p,q in rows if p is None]}

def collatz_unit(unit):
    rows=[]
    for r in range(unit["start"],unit["end"]+1):
        x,a,b=r,1,0
        for j in range(16):
            if x%2:x=(3*x+1)//2;a,b=3*a,3*b+2**j
            else:x//=2
        if a<65536:rows.append([r,a,b,max(2,b//(65536-a)+1)])
    tested=unit["end"]-unit["start"]+1
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":tested,"certified_classes":len(rows),"unresolved_classes":tested-len(rows)}

# Process-local bounded cache of trusted reference calculations, never client data.
from functools import lru_cache
@lru_cache(maxsize=128)
def reference_result(uid):
    unit=next(u for u in units() if u["id"]==uid)
    return json.dumps(compute(unit),sort_keys=True,separators=(",",":"))
