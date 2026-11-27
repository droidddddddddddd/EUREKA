import json, re
from fractions import Fraction

def assess(body, question):
    from engine import approved_benchmark
    data=json.loads(body)
    fields=("hypothesis","method","evidence","limitations")
    report={"schema_valid":all(isinstance(data.get(k),str) and bool(data[k].strip()) for k in fields),"scientifically_verified":False,"novelty_verified":False,"classification":"manual_review_required","checks":[]}
    if not report["schema_valid"]:return report
    if question in BENCHMARKS:return assess_additional(data,question,report)
    if not approved_benchmark(question):return report
    try:
        evidence=json.loads(data["evidence"])
        if not isinstance(evidence,dict) or evidence.get("kind")!="sphere_fourth_moment":return report
        d=evidence.get("dimension")
        value=evidence.get("fourth_moment")
        if type(d) is not int or not 2<=d<=1000000 or not isinstance(value,str) or len(value)>100 or not re.fullmatch(r'[+-]?[0-9]{1,48}(?:/[0-9]{1,48})?',value):return report
        observed=Fraction(value)
        expected=Fraction(3*d,d+2)
        report["checks"].append({"name":"exact_fourth_moment","dimension":d,"expected":str(expected),"submitted":str(observed),"passed":observed==expected})
        report["classification"]="benchmark_value_matches" if observed==expected else "benchmark_value_mismatch"
    except (ValueError,TypeError,ZeroDivisionError):pass
    return report

BENCHMARKS={
 "Benchmark: calculate the greatest common divisor of 123456 and 7890.":"gcd",
 "Benchmark: calculate the determinant of the matrix [[2,3,1],[4,1,5],[7,2,6]].":"determinant",
 "Benchmark: calculate the probability of exactly three heads in eight fair independent coin tosses.":"binomial",
 "Benchmark: calculate the sum of the squares of the integers from 1 through 100.":"sum_squares",
 "Benchmark: calculate the number of spanning trees of the complete graph on six vertices.":"spanning_trees"
}
def assess_additional(data,question,report):
    import math
    kind=BENCHMARKS[question]
    expected={"gcd":math.gcd(123456,7890),"determinant":2*(6-10)-3*(24-35)+(8-7),"binomial":Fraction(math.comb(8,3),2**8),"sum_squares":sum(i*i for i in range(1,101)),"spanning_trees":6**4}[kind]
    try:
        evidence=json.loads(data["evidence"])
        if not isinstance(evidence,dict) or evidence.get("kind")!=kind:return report
        value=evidence.get("value")
        if not isinstance(value,str) or len(value)>100 or not re.fullmatch(r'[+-]?[0-9]{1,48}(?:/[0-9]{1,48})?',value):return report
        observed=Fraction(value)
        passed=observed==expected
        report["checks"].append({"name":kind,"expected":str(expected),"submitted":str(observed),"passed":passed})
        report["classification"]="benchmark_value_matches" if passed else "benchmark_value_mismatch"
    except (ValueError,TypeError,ZeroDivisionError):pass
    return report
