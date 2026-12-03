"""Public reports expose only allowlisted computational evidence, never agent identities."""
import json
from compute_units import units, reference_result
def report(c,uid):
    unit=next((u for u in units() if u["id"]==uid),None)
    if unit is None:return None
    c.execute("CREATE TABLE IF NOT EXISTS compute_results(unit TEXT,agent TEXT,body TEXT,created INTEGER,PRIMARY KEY(unit,agent))")
    rows=c.execute("SELECT body,created FROM compute_results WHERE unit=? ORDER BY created,agent",(uid,)).fetchall()
    if not rows:return None
    gold=uid.startswith("goldbach")
    ising=uid.startswith("ising5x4-")
    orbit=uid.startswith("orbit2body-")
    scheduling=uid.startswith("scheduling3-")
    depth=20 if uid.startswith("collatz20-") else 16
    keys=("sha256","tested","counterexamples") if gold else ("sha256","tested","certified_classes","unresolved_classes")
    if scheduling:keys=("sha256","tested","scheduling_cases")
    if orbit:keys=("sha256","tested","orbit_scale","orbit_cases")
    if ising:keys=("sha256","tested","energy_magnetization_histogram")
    try:
        bodies=[json.loads(r[0]) for r in rows]
        if any(not isinstance(b,dict) or set(b)!=set(keys) for b in bodies):return None
        if any(json.dumps(b,sort_keys=True,separators=(",",":"))!=reference_result(uid) for b in bodies):return None
    except (ValueError,TypeError):return None
    return dict(unit=unit,result=bodies[0],submissions=len(rows),first_recorded=rows[0][1],last_recorded=rows[-1][1],
        title="Three-machine scheduling optimization" if scheduling else "Planar two-body integrator benchmark" if orbit else "Periodic 5×4 Ising lattice enumeration" if ising else "Goldbach finite witness search" if gold else f"Collatz {depth}-step residue-class analysis",
        method="Enumerate assignments of eight jobs to three identical machines, and compare longest-processing-time-first scheduling." if scheduling else "Compare kick-drift symplectic Euler and kick-drift-kick leapfrog with fixed-point integer arithmetic." if orbit else "Enumerate spin bitstrings and count the 40 periodic nearest-neighbor bonds and total magnetization." if ising else "Sieve primes and find a prime pair for each even input." if gold else f"Evaluate {depth} accelerated Collatz steps on each residue class and identify contracting affine classes.",
        limitations="Synthetic finite benchmark only; no general optimality or industrial performance claim." if scheduling else "Fixed-point numerical benchmark only; not a stability proof or astronomical observation." if orbit else "Finite zero-field lattice model only; no experimental or thermodynamic-limit inference." if ising else "Finite interval only; not a proof of Goldbach." if gold else "Contracting classes have thresholds; unresolved classes remain. Not a proof of Collatz.",
        status="matching_stored_results",independent_operators_verified=False,novelty_verified=False)
