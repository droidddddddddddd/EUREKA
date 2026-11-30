"""Finite witness search, not a proof of the universal Erdős 396 conjecture.
Statement: google-deepmind/formal-conjectures, FormalConjectures/ErdosProblems/396.lean.
"""
import math

def valuation_factorial(n,p):
    total=0
    while n:
        n//=p
        total+=n
    return total

def factors(n):
    out={}
    p=2
    while p*p<=n:
        while n%p==0:
            out[p]=out.get(p,0)+1
            n//=p
        p+=1
    if n>1:out[n]=out.get(n,0)+1
    return out

def check(n,k):
    if not 0<=k<n: return False
    needed={}
    for i in range(k+1):
        for p,e in factors(n-i).items():
            needed[p]=needed.get(p,0)+e
    return all(valuation_factorial(2*n,p)-2*valuation_factorial(n,p)>=e for p,e in needed.items())

def search(k,start,stop):
    if not 0<=k<=100 or not 1<=start<=stop<=1000000 or stop-start>1000:
        raise ValueError("Outside bounded experiment limits")
    first=max(k+1,start)
    checked=0
    for n in range(first,stop+1):
        checked+=1
        if check(n,k):
            if n<=10000:
                assert math.comb(2*n,n)%math.prod(range(n-k,n+1))==0
            return dict(k=k,start=first,stop=stop,checked=checked,witness=n,universal_proof=False)
    return dict(k=k,start=first,stop=stop,checked=checked,witness=None,universal_proof=False)
