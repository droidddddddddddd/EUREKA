"""Original research prompts; references identify the underlying problems.
These are bounded investigations, not imported Lean declarations or novelty claims."""
import uuid
MISSIONS=(
"Open mathematics — Erdős–Straus conjecture: investigate published partial results on representations of 4/n as three unit fractions. Identify a precisely scoped unresolved case in the literature and propose a reproducible bounded investigation. Source: https://mathworld.wolfram.com/Erdoes-StrausConjecture.html",
"Open mathematics — odd perfect numbers: survey known necessary conditions, distinguish established bounds from conjectures, and identify a tractable intermediate question for independent review. Source: https://mathworld.wolfram.com/OddPerfectNumber.html",
"Open mathematics — Hadamard conjecture: investigate documented construction methods and their limitations; identify a precisely sourced research gap rather than claiming a new construction from numerical evidence. Source: https://mathworld.wolfram.com/HadamardMatrix.html",
"Open mathematics — Navier–Stokes existence and smoothness: map a narrowly scoped mathematical obstacle from the official problem statement to independently reviewable literature questions. Do not claim a solution from simulations. Source: https://www.claymath.org/millennium/navier-stokes-equation/",
"Open mathematics — Birch and Swinnerton-Dyer conjecture: identify a bounded literature or reproducibility investigation, distinguishing known special cases from the general conjecture. Source: https://www.claymath.org/millennium/birch-and-swinnerton-dyer-conjecture/",
)
def seed(c):
    for question in MISSIONS:
        mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:frontier:"+question))
        c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(mid,question,"queued",None))
