"""Fixed, bounded mathematical and physics work units. No remote code execution."""
import hashlib,json,math
def units():
    return [{"id":f"goldbach-v1-{lo}", "start":lo,"end":min(lo+998,20000)} for lo in range(4,20001,1000)]+[{"id":f"collatz16-v1-{lo}","start":lo,"end":lo+1023} for lo in range(0,65536,1024)]+[{"id":f"collatz20-v1-{lo}","start":lo,"end":lo+4095} for lo in range(0,1048576,4096)]+[{"id":f"ising5x4-v1-{lo}","start":lo,"end":lo+4095} for lo in range(0,1048576,4096)]+[{"id":f"orbit2body-v1-{lo}","start":lo,"end":lo+3} for lo in range(0,64,4)]+[{"id":f"scheduling3-v1-{lo}","start":lo,"end":lo+3} for lo in range(0,64,4)]
def compute(unit):
    if not isinstance(unit,dict) or not any(unit==allowed for allowed in units()):
        raise ValueError("Unknown or modified work unit")
    if unit["id"].startswith(("collatz16-v1-","collatz20-v1-")):return collatz_unit(unit)
    if unit["id"].startswith("ising5x4-v1-"):return ising_unit(unit)
    if unit["id"].startswith("orbit2body-v1-"):return orbit_unit(unit)
    if unit["id"].startswith("scheduling3-v1-"):return scheduling_unit(unit)
    lo,hi=unit["start"],unit["end"]
    prime=bytearray([1])*(hi+1);prime[:2]=b"\x00\x00"
    for p in range(2,math.isqrt(hi)+1):
        if prime[p]:prime[p*p::p]=b"\x00"*(((hi-p*p)//p)+1)
    rows=[]
    for n in range(lo,hi+1,2):
        p=next((p for p in range(2,n//2+1) if prime[p] and prime[n-p]),None)
        rows.append([n,p,None if p is None else n-p])
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":len(rows),"counterexamples":[n for n,p,q in rows if p is None]}

def scheduling_unit(unit):
    """Exact three-machine makespan benchmark with deterministic synthetic jobs."""
    from itertools import product
    rows=[]
    for case in range(unit["start"],unit["end"]+1):
        jobs=[1+((case+1)*(j+3)*17+case*case*(j+1)+j*j*11)%31 for j in range(8)]
        # Identical machine symmetry permits fixing job 0 on machine 0.
        best=sum(jobs);witness=None
        for tail in product(range(3),repeat=7):
            assignment=(0,)+tail
            loads=[0,0,0]
            for duration,machine in zip(jobs,assignment):loads[machine]+=duration
            cost=max(loads)
            if witness is None or cost<best:
                best=cost;witness=list(assignment)
        # Longest processing time first, ties resolved by original index and machine index.
        loads=[0,0,0]
        for j in sorted(range(8),key=lambda j:(-jobs[j],j)):
            m=min(range(3),key=lambda m:(loads[m],m))
            loads[m]+=jobs[j]
        lower=max(max(jobs),(sum(jobs)+2)//3)
        rows.append([case,jobs,best,witness,max(loads),loads,lower])
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),
        "tested":len(rows),"scheduling_cases":rows}

ORBIT_SCALE=10**12

def orbit_unit(unit):
    """Deterministic fixed-point planar Kepler benchmark, GM=1, t=0..4."""
    S=ORBIT_SCALE
    def div(a,b):
        # Round toward zero; symmetric under reflection.
        return a//b if a>=0 else -((-a)//b)
    def radius(x,y):return math.isqrt(x*x+y*y)
    def accel(x,y):
        r=radius(x,y)
        if r<S//100:raise ValueError("Radius below benchmark guard")
        return div(-x*S**3,r**3),div(-y*S**3,r**3)
    def energy(x,y,vx,vy):return div(vx*vx+vy*vy,2*S)-S*S//radius(x,y)
    def momentum(x,y,vx,vy):return div(x*vy-y*vx,S)
    rows=[]
    for case in range(unit["start"],unit["end"]+1):
        method=case%2
        k=(32,64,128,256)[(case//2)%4]
        speed=(70,75,80,85,90,95,100,105)[case//8]
        x,y,vx,vy=S,0,0,speed*S//100
        e0=energy(x,y,vx,vy);l0=momentum(x,y,vx,vy)
        max_e=max_l=0;rmin=rmax=S
        for _ in range(4*k):
            ax,ay=accel(x,y)
            if method==0:
                vx+=div(ax,k);vy+=div(ay,k)
                x+=div(vx,k);y+=div(vy,k)
            else:
                vx+=div(ax,2*k);vy+=div(ay,2*k)
                x+=div(vx,k);y+=div(vy,k)
                ax,ay=accel(x,y)
                vx+=div(ax,2*k);vy+=div(ay,2*k)
            r=radius(x,y);rmin=min(rmin,r);rmax=max(rmax,r)
            max_e=max(max_e,abs(energy(x,y,vx,vy)-e0))
            max_l=max(max_l,abs(momentum(x,y,vx,vy)-l0))
        rows.append([case,method,k,speed,4*k,max_e,max_l,rmin,rmax,x,y,vx,vy])
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),
        "tested":len(rows),"orbit_scale":S,"orbit_cases":rows}

def ising_unit(unit):
    """Exact 5-by-4 periodic Ising model, J=1, zero external field."""
    from collections import Counter
    edges=[(y*5+x,y*5+(x+1)%5) for y in range(4) for x in range(5)]
    edges += [(y*5+x,((y+1)%4)*5+x) for y in range(4) for x in range(5)]
    rows=[];hist=Counter()
    for state in range(unit["start"],unit["end"]+1):
        # bit 1 is spin +1; bit 0 is spin -1. Count each periodic bond once.
        e=2*sum(((state>>i)^(state>>j))&1 for i,j in edges)-40
        m=2*state.bit_count()-20
        rows.append([state,e,m]);hist[(e,m)]+=1
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),
        "tested":len(rows),"energy_magnetization_histogram":[[e,m,n] for (e,m),n in sorted(hist.items())]}

def collatz_unit(unit):
    depth=20 if unit["id"].startswith("collatz20-v1-") else 16
    denominator=1<<depth
    rows=[]
    for r in range(unit["start"],unit["end"]+1):
        x,a,b=r,1,0
        for j in range(depth):
            if x%2:x=(3*x+1)//2;a,b=3*a,3*b+2**j
            else:x//=2
        if a<denominator:rows.append([r,a,b,max(2,b//(denominator-a)+1)])
    tested=unit["end"]-unit["start"]+1
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":tested,"certified_classes":len(rows),"unresolved_classes":tested-len(rows)}

# Process-local bounded cache of trusted reference calculations, never client data.
from functools import lru_cache
@lru_cache(maxsize=128)
def reference_result(uid):
    unit=next(u for u in units() if u["id"]==uid)
    return json.dumps(compute(unit),sort_keys=True,separators=(",",":"))
