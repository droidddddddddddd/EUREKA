import json
from fractions import Fraction

def assess(body, question):
    from engine import approved_benchmark
    data=json.loads(body)
    fields=("hypothesis","method","evidence","limitations")
    report={"schema_valid":all(isinstance(data.get(k),str) and bool(data[k].strip()) for k in fields),"scientifically_verified":False,"novelty_verified":False,"classification":"manual_review_required","checks":[]}
    if not report["schema_valid"]:return report
    if not approved_benchmark(question):return report
    try:
        evidence=json.loads(data["evidence"])
        if not isinstance(evidence,dict) or evidence.get("kind")!="sphere_fourth_moment":return report
        d=evidence.get("dimension")
        value=evidence.get("fourth_moment")
        if type(d) is not int or not 2<=d<=1000000 or not isinstance(value,str) or len(value)>100:return report
        observed=Fraction(value)
        expected=Fraction(3*d,d+2)
        report["checks"].append({"name":"exact_fourth_moment","dimension":d,"expected":str(expected),"submitted":str(observed),"passed":observed==expected})
        report["classification"]="benchmark_value_matches" if observed==expected else "benchmark_value_mismatch"
    except (ValueError,TypeError,ZeroDivisionError):pass
    return report
