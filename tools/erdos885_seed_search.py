"""Exact bounded search for the k=5 case of Erdős #885.

Source: https://www.erdosproblems.com/885
Known reduction: https://erdosproblems.ai/wiki/problems/divisors/E0885
No global bound or novelty is claimed. If no witness is found, only the
range where the two smallest shared differences are <= bound is excluded.
Run locally with Python; no third-party dependencies.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
from math import isqrt
import json


def differences(n):
    return frozenset(n//a-a for a in range(1,isqrt(n)+1) if n%a==0)


def both(x,y):
    """All positive N whose factor differences include x and y, 0<=x<y."""
    delta=y*y-x*x
    for u in range(1,isqrt(delta)+1):
        if delta%u:continue
        v=delta//u
        if v<=u or (u+v)%2:continue
        s=(v-u)//2
        if s<=x or (s-x)%2:continue
        n=(s*s-x*x)//4
        yield n


def search(bound):
    if type(bound) is not int or not 1<=bound<=200:
        raise ValueError("Reference search supports bound 1..200")
    ds=lru_cache(maxsize=20000)(differences)
    pairs=eligible=maximum=0
    for x in range(bound):
        for y in range(x+1,bound+1):
            pairs+=1
            ns=sorted(set(both(x,y)))
            maximum=max(maximum,len(ns))
            if len(ns)<5:continue
            eligible+=1
            supports=defaultdict(set)
            for n in ns:
                assert {x,y}<=ds(n)
                for d in ds(n):
                    if d>y:supports[d].add(n)
            cols=[(d,v) for d,v in sorted(supports.items()) if len(v)>=5]
            for i,(a,sa) in enumerate(cols):
                for j in range(i+1,len(cols)):
                    b,sb=cols[j]
                    ab=sa&sb
                    if len(ab)<5:continue
                    for d,sd in cols[j+1:]:
                        common=ab&sd
                        if len(common)>=5:
                            witness=dict(integers=sorted(common)[:5],differences=[x,y,a,b,d])
                            return dict(bound=bound,pairs=pairs,eligible_pairs=eligible,max_candidate_integers=maximum,
                                        witness=witness,search_complete=False)
    return dict(bound=bound,pairs=pairs,eligible_pairs=eligible,max_candidate_integers=maximum,
                witness=None,search_complete=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bound",type=int,default=100)
    print(json.dumps(search(p.parse_args().bound),sort_keys=True))
