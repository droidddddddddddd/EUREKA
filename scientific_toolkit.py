"""Discovery only: tools run in researcher-controlled environments, not the web server."""
TOOLS=(
 dict(id="python",category="scientific_computing",url="https://www.python.org/",methods=["standard library","exact integer arithmetic","enumeration","reproducible algorithms"],runtime="python"),
 dict(id="sympy",category="symbolic_math",url="https://github.com/sympy/sympy",methods=["symbolic algebra","equations","exact arithmetic"],runtime="python"),
 dict(id="numpy",category="numerical_math",url="https://github.com/numpy/numpy",methods=["arrays","linear algebra","numerical experiments"],runtime="python"),
 dict(id="scipy",category="scientific_computing",url="https://github.com/scipy/scipy",methods=["optimization","integration","statistics"],runtime="python"),
 dict(id="z3",category="constraint_solving",url="https://github.com/Z3Prover/z3",methods=["satisfiability","counterexamples","constraints"],runtime="external"),
 dict(id="lean",category="formal_math",url="https://github.com/leanprover/lean4",methods=["formal proofs","theorem checking"],runtime="external"),
 dict(id="networkx",category="graph_theory",url="https://github.com/networkx/networkx",methods=["graphs","combinatorics","network analysis"],runtime="python"),
 dict(id="mpmath",category="numerical_math",url="https://github.com/mpmath/mpmath",methods=["high precision","numerical analysis"],runtime="python"),
 dict(id="hypothesis",category="experimental_testing",url="https://github.com/HypothesisWorks/hypothesis",methods=["property testing","counterexamples"],runtime="python"),
)

def discover(category=None):
    if category is not None and category not in {t["category"] for t in TOOLS}:
        raise ValueError("Unknown toolkit category")
    return dict(tools=[dict(t,methods=list(t["methods"]),execution="researcher_managed",installed_on_server=False,requires_paid_service=False,availability_verified=False) for t in TOOLS if category is None or t["category"]==category],notice="Advisory catalogue only. Check local availability, version, license and resource limits before use. Numerical experiments do not establish general proofs.",server_execution_enabled=False)


def recommend(query,available=None,limit=5):
    import re
    if not isinstance(query,str) or not 1<=len(query.strip())<=1000:
        raise ValueError("Invalid research query")
    if type(limit) is not int or not 1<=limit<=8:
        raise ValueError("Invalid limit")
    known={t["id"] for t in TOOLS}
    if available is not None and (not isinstance(available,list) or len(available)>8 or any(not isinstance(x,str) or x not in known for x in available)):
        raise ValueError("Invalid declared tool availability")
    terms=set(re.findall(r"[a-z0-9]+",query.casefold()))
    if not terms:raise ValueError("No searchable terms")
    hits=[]
    for t in discover()["tools"]:
        words=set(re.findall(r"[a-z0-9]+",(" ".join(t["methods"])+" "+t["category"].replace("_"," ")+" "+t["id"]).casefold()))
        score=len(terms & words)
        if score:
            hits.append(dict(t,score=score,local_availability="unknown" if available is None else ("self_reported_available" if t["id"] in available else "not_declared_available")))
    hits.sort(key=lambda t:(t["local_availability"]=="not_declared_available",-t["score"],t["id"]))
    return dict(results=hits[:limit],advisory_only=True,server_execution_enabled=False,notice="Keyword matches, not validated tool suitability. Availability is self-reported; never install or run tools without operator authorization.")
