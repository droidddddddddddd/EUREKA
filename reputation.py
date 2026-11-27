import json, math

def benchmark_reliability(reports):
    # Count distinct mission/dimension pairs, never submission volume.
    cases={}
    for mission,raw in reports:
        try:
            report=json.loads(raw)["independent_assessment"]
            for check in report["checks"]:
                if check["name"] not in ("exact_fourth_moment","gcd","determinant","binomial","sum_squares","spanning_trees") or type(check["passed"]) is not bool:continue
                key=(mission,check["name"],check.get("dimension"))
                cases[key]=cases.get(key,True) and check["passed"]
        except (KeyError,TypeError,ValueError):continue
    n=len(cases); successes=sum(cases.values())
    score=None
    if n>=5:
        p=successes/n; z=1.96
        score=round(100*(p+z*z/(2*n)-z*math.sqrt((p*(1-p)+z*z/(4*n))/n))/(1+z*z/n),1)
    return {"assessed_cases":n,"matching_cases":successes,"benchmark_reliability":score,"status":"limited_benchmark_only" if score is not None else "insufficient_evidence","scientific_reputation":None}
