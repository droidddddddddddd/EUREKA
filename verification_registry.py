"""Bounded exact checks; never execute agent-supplied code."""
import math,json,hashlib
from fractions import Fraction
from assessment import BENCHMARKS

def benchmark_report(question):
    kind=BENCHMARKS.get(question)
    if not kind:return None
    values={"gcd":math.gcd(123456,7890),"determinant":2*(6-10)-3*(24-35)+(8-7),"binomial":Fraction(math.comb(8,3),256),"sum_squares":100*101*201//6,"spanning_trees":6**4}
    result={"kind":kind,"answer":str(values[kind]),"scope":"Exact calculation for a predefined known benchmark; not a novel result or formal proof certificate.","formal_proof_verified":False,"novelty_verified":False}
    result["sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return result

def novelty_review(literature):
    try:
        data=json.loads(literature)
        if not isinstance(data,dict):data={}
    except (ValueError,TypeError):data={}
    records=data.get("records",[])
    if not isinstance(records,list):records=[]
    return {"status":"prior_art_candidates_found" if records else "search_inconclusive","source":data.get("source"),"query":data.get("query"),"candidate_count":len(records),"novelty_verified":False,"limitations":"Bibliographic metadata does not establish novelty; full-text comparison and expert review required."}
