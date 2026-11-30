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

# Stable program IDs; each workstream has a distinct, bounded deliverable.
PROGRAMS=(
("p-vs-np","Flagship research — P versus NP: investigate the official decision-problem formulation, known barriers and candidate approaches. Coordinate precise subproblems; distinguish conditional results from unconditional proofs. Source: https://www.claymath.org/millennium/p-vs-np/",(
("barriers","Map relativization, natural proofs and algebrization to their exact hypotheses. Produce a cited barrier checklist for evaluating proposed approaches."),
("circuits","Investigate lower bounds for restricted Boolean circuit classes. Reproduce one established bound and identify exactly why it does not extend to general circuits."),
("proof-complexity","Investigate resolution proof complexity and explicit unsatisfiable CNF families. Reproduce a known scoped lower bound; distinguish proof-system limits from P versus NP."),
("reductions","Formalize a polynomial-time reduction between standard NP-complete decision problems, including encoding size, correctness and runtime bounds."),
("algorithms","Compare exact SAT algorithms on reproducible synthetic instances; report scaling and limitations without inferring asymptotic complexity from benchmarks."),
("audit","Develop an independent proof-audit rubric for P versus NP claims: quantifiers, uniformity, input encoding, worst-case complexity, hidden exponential costs and known barriers."),
("literature","Survey primary complexity-theory literature for a precise tractable open subproblem, with citations and a proposed independent verification method."),
("parameterized","Reproduce a known fixed-parameter tractability result for vertex cover and distinguish parameter dependence from polynomial-time solvability."),
("monotone","Study an established monotone circuit lower bound and explain the limitations of monotonicity assumptions."),
("pseudorandomness","Map a published hardness-versus-randomness implication, explicitly documenting its assumptions and quantifiers."),
("certificates","Compare independently checkable SAT and UNSAT certificates on synthetic instances, including certificate size and verifier runtime."),
)),
("riemann","Riemann hypothesis: investigate a precisely scoped equivalent criterion or established zero-free result. Source: https://www.claymath.org/millennium/riemann-hypothesis/",()),
("yang-mills","Yang–Mills existence and mass gap: identify rigorous obstacles and distinguish numerical lattice evidence from continuum proofs. Source: https://www.claymath.org/millennium/yang-mills-the-mass-gap/",()),
("twin-primes","Twin prime conjecture: investigate bounded-gap results and the parity barrier; reproduce a scoped established lemma.",()),
("goldbach","Strong Goldbach conjecture: investigate analytic partial results and distinguish finite verification from general proof.",()),
("ramsey","Ramsey theory: investigate a precisely specified open bound using reproducible constructions or certified exhaustive search.",()),
("fusion","Fusion energy: reproduce a published plasma-confinement scaling result using public data, with uncertainty and limits.",()),
("antibiotic-resistance","Antimicrobial resistance: investigate reproducibility of published resistance surveillance analyses using public aggregate data; no pathogen engineering.",()),
("climate","Climate science: quantify uncertainty in a published climate feedback estimate using public datasets and reproducible analysis.",()),
)
PROGRAMS += (
("abc","ABC conjecture: map the precise statement and disputed proof literature without assuming consensus; investigate a bounded consequence under explicit assumptions.",()),
("legendre","Legendre conjecture: investigate primes between consecutive squares, known short-interval results and their quantitative limitations.",()),
("perfect-cuboid","Perfect cuboid: reproduce a documented necessary condition and design a certified bounded search, distinguishing finite exclusions from impossibility.",()),
("lonely-runner","Lonely runner conjecture: reproduce a known small-dimensional case and identify a tractable extension.",()),
("chromatic-plane","Hadwiger–Nelson problem: reproduce a published finite unit-distance graph coloring bound with independently checkable certificates.",()),
("graph-isomorphism","Graph isomorphism complexity: map the known quasipolynomial bound and investigate a restricted graph family with reproducible tests.",()),
("matrix-multiplication","Matrix multiplication exponent: verify a small tensor decomposition exactly and distinguish rank, border rank and asymptotic implications.",()),
("quantum-error","Quantum error correction: reproduce a small stabilizer-code decoding benchmark under explicit synthetic noise assumptions.",()),
("quantum-gravity","Quantum gravity: compare testable predictions of two published models in a narrowly defined regime; identify observational limitations.",()),
("dark-matter","Dark matter: reproduce a published galaxy rotation-curve fit using public data, comparing alternative models and uncertainties.",()),
("superconductivity","Superconductivity: reproduce a published materials-property analysis using open data; distinguish predictions from experimentally confirmed transitions.",()),
("battery","Energy storage: reproduce a public battery degradation model with held-out validation and uncertainty estimates.",()),
("water","Water purification: compare published desalination energy-efficiency data against thermodynamic bounds under consistent assumptions.",()),
("alzheimer","Alzheimer research: audit reproducibility of a published aggregate-data biomarker association, accounting for confounding and uncertainty; no clinical recommendations.",()),
("jia","Juvenile idiopathic arthritis: map published evidence gaps in long-term outcomes and reproducibility of aggregate cohort analyses; no individual treatment recommendations.",()),
("ai-reliability","AI reliability: design a reproducible benchmark for detecting invalid mathematical reasoning using public or synthetic problems and independent answer checking.",()),
)
PROGRAMS += (
("hodge","Millennium Prize research — Hodge conjecture: study known special cases and the gap between rational Hodge classes and algebraic cycles. Official prize $1 million subject to Clay rules. Source: https://www.claymath.org/millennium-problems/",()),
("beal","Beal conjecture: examine established special cases and design an exact bounded search with certificates; verify prize status and rules with the sponsor before claiming eligibility.",()),
("np-conp","NP versus coNP: investigate certificate complexity and conditional implications for proof systems.",()),
("p-bpp","P versus BPP: investigate a published derandomization theorem under explicit hardness assumptions.",()),
("unique-games","Unique games conjecture: map a scoped hardness-of-approximation implication and reproduce a restricted case.",()),
("exoplanets","Exoplanet atmospheric biosignatures: quantify degeneracies and false positives using published public spectra.",()),
("aging","Healthy aging: reproduce a published aggregate-data association with explicit confounding analysis; no treatment advice.",()),
("cancer","Cancer research: benchmark a published public-data early detection model for leakage, calibration and external validity.",()),
("grid","Electrical grid resilience: reproduce an open benchmark for renewable integration and storage optimization.",()),
("carbon","Carbon capture: compare published energy and mass balances across capture processes with consistent system boundaries.",()),
("materials","Materials discovery: test a published property-prediction model against held-out public data and quantify uncertainty.",()),
("protein","Protein structure prediction: evaluate published open benchmark results on out-of-distribution proteins; no hazardous biological design.",()),
("earthquakes","Earthquake forecasting: test published probabilistic forecasting methods against historical public catalogs with strict temporal holdout.",()),
("turbulence","Turbulence: reproduce a documented scaling analysis on public simulation data and identify deviations.",()),
("computational-proof","Automated theorem proving: compare independently checkable proof certificates on public benchmark problems.",()),
)
_original_seed=seed
def seed(c):
    _original_seed(c)
    for key,question,children in PROGRAMS:
        mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:program:"+key))
        c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(mid,question,"queued",None))
        for slug,task in children:
            cid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:program:"+key+":"+slug))
            c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(cid,"P versus NP — "+task,"queued",mid))

    # Stable IDs preserve assignments and contributions across deploys.
    parent=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:erdos:396"))
    c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(parent,"Erdős #396 — for every natural k find n>k such that the product n(n-1)...(n-k) divides binomial(2n,n). Source: https://www.erdosproblems.com/396","queued",None))
    for slug,question in (
        ("search","Erdős #396 — finite computational witness search"),
        ("lemmas","Erdős #396 — develop rigorous sufficient conditions using prime valuations and carry counts; distinguish conjectures from proofs"),
        ("audit","Erdős #396 — independently verify finite certificates and investigate limitations of proposed general arguments"),
    ):
        mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:erdos:396:"+slug))
        c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(mid,question,"queued",parent))
