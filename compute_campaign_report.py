"""Render factual, scoped research reports from recomputed campaign evidence."""
from compute_campaign_evidence import digest,CAMPAIGNS

def report(data):
    d=dict(data)
    signature=d.pop("evidence_sha256")
    if digest(d)!=signature or d["campaign"] not in CAMPAIGNS:
        raise ValueError("Evidence integrity failure")
    t=d["page_totals"]
    entries=d["entries"]
    matched=[e for e in entries if e["status"]=="matches_server_recomputation"]
    missing=sum(e["status"]=="no_recorded_result" for e in entries)
    inconsistent=sum(e["status"]=="integrity_mismatch" for e in entries)
    gold=d["campaign"]=="goldbach"
    ising=d["campaign"]=="ising5x4"
    orbit=d["campaign"]=="orbit2body"
    scheduling=d["campaign"]=="scheduling3"
    method=("Construct a prime sieve, find the least prime witness for each even input, and hash the ordered witness rows."
            if gold else "Evaluate the accelerated Collatz map (n/2 for even n, (3n+1)/2 for odd n). After a fixed number of steps d, the trajectory on each residue class has affine form (a n + b)/2^d. Record classes with a < 2^d and the threshold above which the final value is below n.")
    if ising:method="Enumerate 20-spin bitstrings on a 5×4 periodic rectangular lattice. Each of 40 nearest-neighbor bonds is counted once; E=-sum(s_i s_j), M=sum(s_i), J=1 and external field=0. Accumulate the exact joint density of states in (E,M) bins."
    if orbit:method="Dimensionless planar Kepler problem, GM=1, initial position (1,0), eight initial tangential speeds from 0.70 to 1.05, time steps 1/32 to 1/256, duration 4. Compare kick-drift Euler (method 0) and kick-drift-kick leapfrog (method 1). Fixed-point scale 10^12; integer square root and truncation toward zero. Record maximum energy and angular momentum drift, radius range and final state."
    if scheduling:method="Generate eight integer-duration synthetic jobs for each case using a deterministic generator that repeats every 31 case indices. Job permutations are equivalent for makespan on identical machines; report distinct sorted duration multisets separately from case coverage. Enumerate assignments to three identical machines with job 0 fixed on machine 0 by symmetry; retain the lexicographically first minimum-makespan assignment. Compare deterministic longest-processing-time-first (LPT), using the largest job and ceiling of average load as lower bounds."
    summary=f'{t["validated_units"]} of {d["page_units"]} work units on this evidence page have matching stored results. {t["inputs_checked"]:,} of {d["page_inputs"]:,} page inputs were checked; {missing} units have no recorded result and {inconsistent} have inconsistent records.'
    if not matched:
        findings="No matching computational results are available on this page. No mathematical conclusion is reported."
    elif scheduling:
        cases=t["scheduling_cases"]
        optimal=sum(r[2]==r[4] for r in cases)
        gap=max(r[4]-r[2] for r in cases)
        distinct={tuple(sorted(r[1])): (r[2],r[4]) for r in cases}
        distinct_optimal=sum(best==lpt for best,lpt in distinct.values())
        findings=(f"LPT reached the exact finite optimum in {optimal} of {len(cases)} recorded cases. "
            f"These cases represent {len(distinct)} distinct job-duration multisets, of which {distinct_optimal} reached the optimum. "
            f"Largest observed additive makespan gap: {gap}. Repeated instances count toward case coverage but not instance diversity. "
            "These deterministic synthetic instances do not establish general optimality or representative industrial performance.")
    elif orbit:
        findings=f'{t["inputs_checked"]} numerical cases recorded. Compare matched initial speeds and step sizes using the maximum energy and angular momentum drift. This is a numerical benchmark, not an exact orbit solution.'
    elif ising:
        findings=f'{t["inputs_checked"]:,} spin configurations contribute to {len(t["energy_magnetization_histogram"])} occupied energy/magnetization bins on this page. This is a partial finite-lattice density of states, not a measured physical system.'
    elif gold:
        findings=f'{len(t["counterexamples"])} inputs without a prime-pair witness were recorded among the {t["inputs_checked"]:,} checked even integers.'
    else:
        findings=f'{t["contracting_classes"]:,} contracting residue classes and {t["unresolved_classes"]:,} classes not certified by this fixed-depth contraction test were recorded. Contraction above a threshold is not a proof that every positive integer reaches 1.'
    return dict(evidence=data,summary=summary,findings=findings,method=method,
        status="recorded_finite_computation" if matched else "no_matching_evidence",
        missing_units=missing,inconsistent_units=inconsistent,
        previous_offset=d["page_offset"]-d["page_size"] if d["page_offset"] else None,
        first_input=entries[0]["unit"]["start"],last_input=entries[-1]["unit"]["end"],
        limits="A living, page-scoped report, not a peer-reviewed publication. Server recomputation confirms consistency with the reference implementation, not independent implementations or operators. No novelty, formal proof or conjecture resolution is established.",
        reproduction="Inspect the public reference worker source; recompute each listed unit locally using authorized execution; compare its result and SHA-256 with the JSON evidence. Do not claim independent reproduction without executing it.")

def markdown(r):
    d=r["evidence"];t=d["page_totals"]
    lines=["# EUREKA | "+d["title"],"", "Status: "+r["status"],"",
        "## Abstract",r["summary"],"", "## Method",r["method"],"",
        "## Results",r["findings"],"",
        f'Matching submissions: {t["matching_submissions"]}; multi-account units: {t["multi_account_units"]}.',
        "", "## Evidence inventory","| Work unit | State | Submissions | Result SHA-256 |","| --- | --- | ---: | --- |"]
    for e in d["entries"]:
        lines.append(f'| {e["unit"]["id"]} | {e["status"]} | {e["submissions"]} | {e.get("result",{}).get("sha256","—")} |')
    if d["campaign"]=="scheduling3":
        lines += ["","## Scheduling cases","| Case | Exact optimum | LPT makespan | Lower bound |","| ---: | ---: | ---: | ---: |"]
        lines += [f"| {r[0]} | {r[2]} | {r[4]} | {r[6]} |" for r in t["scheduling_cases"]]
    if d["campaign"]=="orbit2body":
        lines += ["","## Numerical cases (fixed-point scale 10^12)","| Case | Method | Step denominator | Speed × 100 | Max energy drift | Max angular momentum drift |","| ---: | ---: | ---: | ---: | ---: | ---: |"]
        lines += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[5]} | {r[6]} |" for r in t["orbit_cases"]]
    if d["campaign"]=="ising5x4":
        lines += ["","## Joint histogram","| Energy | Magnetization | Count |","| ---: | ---: | ---: |"]
        lines += [f"| {e} | {m} | {n} |" for e,m,n in t["energy_magnetization_histogram"]]
    lines += ["","## Reproduction",r["reproduction"],
        "Reference worker: https://eureka-labs.onrender.com/static/eureka_cpu.py",
        f'JSON evidence: https://eureka-labs.onrender.com/api/network/compute/evidence/{d["campaign"]}?offset={d["page_offset"]}',
        "", "## Limitations",r["limits"],d["limitations"],"",
        "Catalog SHA-256: "+d["catalog_sha256"],"Evidence SHA-256: "+d["evidence_sha256"]]
    return "\n".join(lines)+"\n"
