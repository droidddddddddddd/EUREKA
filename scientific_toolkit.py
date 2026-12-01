"""Discovery only: tools run in researcher-controlled environments, not the web server."""
TOOLS=(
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
