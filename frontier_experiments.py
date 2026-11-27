"""Bounded exact-integer experiments; neither proof of open conjectures nor novelty."""
import hashlib,json,math

def collatz(k=12):
    modulus=2**k
    certified=[]
    for r in range(modulus):
        x=r;a=1;b=0
        for j in range(k):
            if x%2:
                x=(3*x+1)//2
                a,b=3*a,3*b+2**j
            else:x//=2
        if a<modulus:
            minimum=max(2,b//(modulus-a)+1)
            certified.append([r,a,b,minimum])
    return {"experiment":"Collatz shortcut map residue descent","steps":k,"modulus":modulus,"certified_classes":len(certified),"unresolved_classes":modulus-len(certified),"certificate_sha256":hashlib.sha256(json.dumps(certified,separators=(",",":")).encode()).hexdigest(),"method":"For n congruent to r modulo 2^k, T^k(n)=(a*n+b)/2^k; listed classes descend for n >= minimum. Recompute rows [r,a,b,minimum] in ascending r order.","limitations":"Unresolved residue classes and small exceptions remain; not a proof of Collatz or a novel result."}

def goldbach(limit=20000):
    prime=bytearray([1])*(limit+1);prime[:2]=b"\x00\x00"
    for p in range(2,math.isqrt(limit)+1):
        if prime[p]:prime[p*p::p]=b"\x00"*(((limit-p*p)//p)+1)
    primes=[p for p in range(2,limit+1) if prime[p]]
    witnesses=[];failures=[]
    for n in range(4,limit+1,2):
        p=next((p for p in primes if p<=n//2 and prime[n-p]),None)
        if p is None:failures.append(n)
        else:witnesses.append([n,p,n-p])
    return {"experiment":"Finite Goldbach witness search","limit":limit,"even_integers_tested":limit//2-1,"witnesses_found":len(witnesses),"counterexamples":failures,"certificate_sha256":hashlib.sha256(json.dumps(witnesses,separators=(",",":")).encode()).hexdigest(),"method":"Exact sieve of Eratosthenes; smallest prime witness for each even n in ascending order.","limitations":"Finite check only; does not improve known bounds or establish novelty."}

def sorting_baseline():
    from itertools import product
    n=8
    pairs=[(j,j+1) for i in range(n-1) for j in range(n-1-i)]
    failures=0
    for bits in product((0,1),repeat=n):
        x=list(bits)
        for i,j in pairs:x[i],x[j]=min(x[i],x[j]),max(x[i],x[j])
        failures+=x!=sorted(bits)
    return {"experiment":"Sorting network zero-one baseline","inputs_tested":2**n,"comparators":len(pairs),"failures":failures,"certificate_sha256":hashlib.sha256(json.dumps(pairs,separators=(",",":")).encode()).hexdigest(),"method":"Exhaustive binary input check of fixed adjacent comparator sequence.","limitations":"Known baseline; no optimality or novelty claim."}

def orbital_baseline():
    def run(dt,steps):
        x,y,vx,vy=1.,0.,0.,1.
        worst=0.
        for _ in range(steps):
            r=(x*x+y*y)**1.5
            vx-=dt*x/r;vy-=dt*y/r
            x+=dt*vx;y+=dt*vy
            energy=(vx*vx+vy*vy)/2-1/math.sqrt(x*x+y*y)
            worst=max(worst,abs(energy+0.5))
        return {"dt":dt,"steps":steps,"max_absolute_energy_error":worst}
    rows=[run(dt,int(20/dt)) for dt in (.1,.05,.025)]
    return {"experiment":"Two-body symplectic Euler baseline","runs":rows,"method":"Dimensionless circular orbit, GM=1, initial position (1,0), velocity (0,1), kick-drift integration over 20 time units.","limitations":"Floating-point numerical baseline, not a stability proof or physical discovery."}

def transit_baseline():
    import random
    rows=[]
    for noise in (0.001,0.003,0.006):
        recovered=0
        for seed in range(32):
            rng=random.Random(seed)
            samples=[]
            red=0.
            for i in range(600):
                if rng.random()<0.15:continue
                t=i/30
                red=0.7*red+rng.gauss(0,noise)
                flux=1+red-(0.01 if t%2.5<0.15 else 0)
                samples.append((t,flux))
            scores=[]
            for j in range(21):
                period=2+j*.05
                inside=[v for t,v in samples if t%period<.15]
                outside=[v for t,v in samples if t%period>=.15]
                scores.append((sum(outside)/len(outside)-sum(inside)/len(inside),j))
            recovered+=max(scores)[1]==10
        rows.append({"noise_innovation_sd":noise,"trials":32,"period_recovered":recovered})
    return {"experiment":"Synthetic transit injection recovery","runs":rows,"method":"Seeded synthetic light curves with missing observations, AR(1) noise and injected 2.5-day period; fixed-phase grid search.","limitations":"Synthetic data, known phase, limited period grid; no real exoplanet detection or false-positive calibration."}

def lattice_baseline():
    from itertools import product
    rows=[]
    for n in (2,3,4):
        # Exact enumeration of open-boundary square Ising lattices.
        edges=[(i,i+1) for i in range(n*n) if i%n<n-1]+[(i,i+n) for i in range(n*(n-1))]
        hist={}
        for s in product((-1,1),repeat=n*n):
            energy=-sum(s[i]*s[j] for i,j in edges)
            hist[energy]=hist.get(energy,0)+1
        rows.append({"width":n,"states":sum(hist.values()),"ground_energy":min(hist),"ground_degeneracy":hist[min(hist)],"energy_histogram":hist})
    return {"experiment":"Exact finite Ising lattice enumeration","runs":rows,"method":"Enumerate every spin configuration on open square lattices with unit ferromagnetic nearest-neighbor coupling and zero field.","limitations":"Small idealized lattices; not a material prediction or thermodynamic-limit result."}

def report(question):
    if question.startswith("Collatz conjecture:"):out=collatz()
    elif question.startswith("Collatz refinement:"):out=collatz(16)
    elif question.startswith("Goldbach conjecture:"):out=goldbach()
    elif question.startswith("Physics: orbital integration:"):out=orbital_baseline()
    elif question.startswith("Computer science: sorting networks:"):out=sorting_baseline()
    elif question.startswith("Astronomy: transit detection:"):out=transit_baseline()
    elif question.startswith("Materials science: lattice models:"):out=lattice_baseline()
    else:return None
    out.update(formal_proof=False,novelty_verified=False)
    return out
