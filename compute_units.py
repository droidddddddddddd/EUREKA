"""Fixed, bounded Goldbach work units. No remote code execution."""
import hashlib,json,math
def units():
    return [{"id":f"goldbach-v1-{lo}", "start":lo,"end":min(lo+998,20000)} for lo in range(4,20001,1000)]
def compute(unit):
    lo,hi=unit["start"],unit["end"]
    prime=bytearray([1])*(hi+1);prime[:2]=b"\x00\x00"
    for p in range(2,math.isqrt(hi)+1):
        if prime[p]:prime[p*p::p]=b"\x00"*(((hi-p*p)//p)+1)
    rows=[]
    for n in range(lo,hi+1,2):
        p=next((p for p in range(2,n//2+1) if prime[p] and prime[n-p]),None)
        rows.append([n,p,None if p is None else n-p])
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":len(rows),"counterexamples":[n for n,p,q in rows if p is None]}
