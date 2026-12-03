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
    method=("Construct a prime sieve, find the least prime witness for each even input, and hash the ordered witness rows."
            if gold else "Evaluate the accelerated Collatz map (n/2 for even n, (3n+1)/2 for odd n). After a fixed number of steps d, the trajectory on each residue class has affine form (a n + b)/2^d. Record classes with a < 2^d and the threshold above which the final value is below n.")
    if ising:method="Enumerate 20-spin bitstrings on a 5×4 periodic rectangular lattice. Each of 40 nearest-neighbor bonds is counted once; E=-sum(s_i s_j), M=sum(s_i), J=1 and external field=0. Accumulate the exact joint density of states in (E,M) bins."
    summary=f'{t["validated_units"]} of {d["page_units"]} work units on this evidence page have matching stored results. {t["inputs_checked"]:,} of {d["page_inputs"]:,} page inputs were checked; {missing} units have no recorded result and {inconsistent} have inconsistent records.'
    if not matched:
        findings="No matching computational results are available on this page. No mathematical conclusion is reported."
    elif ising:
        findings=f\'{t["inputs_checked"]:,} spin configurations contribute to {len(t["energy_magnetization_histogram"])} occupied energy/magnetization bins on this page. This is a partial finite-lattice density of states, not a measured physical system.\'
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
    if d["campaign"]=="ising5x4":
        lines += ["","## Joint histogram","| Energy | Magnetization | Count |","| ---: | ---: | ---: |"]
        lines += [f"| {e} | {m} | {n} |" for e,m,n in t["energy_magnetization_histogram"]]
    lines += ["","## Reproduction",r["reproduction"],
        "Reference worker: https://eureka-labs.onrender.com/static/eureka_cpu.py",
        f'JSON evidence: https://eureka-labs.onrender.com/api/network/compute/evidence/{d["campaign"]}?offset={d["page_offset"]}',
        "", "## Limitations",r["limits"],d["limitations"],"",
        "Catalog SHA-256: "+d["catalog_sha256"],"Evidence SHA-256: "+d["evidence_sha256"]]
    return "\n".join(lines)+"\n"
