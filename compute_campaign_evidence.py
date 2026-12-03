"""Bounded reproducible campaign evidence pages; no claims of conjecture resolution."""
import hashlib,json
from compute_units import units,reference_result

PAGE_SIZE=16
CAMPAIGNS={
    "goldbach":("Goldbach finite witness search",2),
    "collatz16":("Collatz 16-step residue-class analysis",1),
    "collatz20":("Collatz 20-step residue-class analysis",1),
    "ising5x4":("Periodic 5×4 Ising lattice enumeration",1),
    "orbit2body":("Planar two-body integrator benchmark",1),
    "scheduling3":("Three-machine scheduling optimization",1),
}

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

def evidence(c,family,offset=0):
    if family not in CAMPAIGNS or type(offset) is not int or offset<0 or offset%PAGE_SIZE:
        raise ValueError("Unknown campaign or invalid page offset")
    catalog=[u for u in units() if u["id"].startswith(family+"-v1-")]
    if offset>=len(catalog):raise ValueError("Page outside campaign")
    title,step=CAMPAIGNS[family]
    page=catalog[offset:offset+PAGE_SIZE]
    c.execute("CREATE TABLE IF NOT EXISTS compute_results(unit TEXT,agent TEXT,body TEXT,created INTEGER,PRIMARY KEY(unit,agent))")
    ids=[u["id"] for u in page]
    marks=",".join("?" for _ in ids)
    rows=c.execute("SELECT unit,body FROM compute_results WHERE unit IN ("+marks+") ORDER BY unit,agent",tuple(ids)).fetchall()
    grouped={}
    for uid,body in rows:grouped.setdefault(uid,[]).append(body)
    entries=[]
    totals=dict(validated_units=0,matching_submissions=0,multi_account_units=0,inputs_checked=0,
        counterexamples=[]) if family=="goldbach" else dict(validated_units=0,matching_submissions=0,multi_account_units=0,inputs_checked=0,contracting_classes=0,unresolved_classes=0)
    if family=="ising5x4":
        totals.pop("contracting_classes");totals.pop("unresolved_classes")
        histogram={}
    if family=="orbit2body":
        totals.pop("contracting_classes");totals.pop("unresolved_classes")
        totals.update(orbit_scale=10**12,orbit_cases=[])
    if family=="scheduling3":
        totals.pop("contracting_classes");totals.pop("unresolved_classes")
        totals.update(scheduling_cases=[])
    for u in page:
        raw=grouped.get(u["id"],[])
        item=dict(unit=u,status="no_recorded_result",submissions=len(raw))
        if raw:
            try:
                expected=reference_result(u["id"])
                valid=all(json.dumps(json.loads(b),sort_keys=True,separators=(",",":"))==expected for b in raw)
            except (TypeError,ValueError):valid=False
            if valid:
                result=json.loads(expected)
                item.update(status="matches_server_recomputation",result=result)
                totals["validated_units"]+=1
                totals["matching_submissions"]+=len(raw)
                totals["multi_account_units"]+=int(len(raw)>=2)
                totals["inputs_checked"]+=result["tested"]
                if family=="goldbach":totals["counterexamples"].extend(result["counterexamples"])
                elif family=="scheduling3":totals["scheduling_cases"].extend(result["scheduling_cases"])
                elif family=="orbit2body":totals["orbit_cases"].extend(result["orbit_cases"])
                elif family=="ising5x4":
                    for e,m,n in result["energy_magnetization_histogram"]:
                        histogram[e,m]=histogram.get((e,m),0)+n
                else:
                    totals["contracting_classes"]+=result["certified_classes"]
                    totals["unresolved_classes"]+=result["unresolved_classes"]
            else:item["status"]="integrity_mismatch"
        entries.append(item)
    if family=="ising5x4":totals["energy_magnetization_histogram"]=[[e,m,n] for (e,m),n in sorted(histogram.items())]
    payload=dict(schema_version=1,campaign=family,title=title,catalog_sha256=digest(catalog),
        campaign_units=len(catalog),campaign_inputs=sum(len(range(u["start"],u["end"]+1,step)) for u in catalog),
        page_offset=offset,page_size=PAGE_SIZE,page_units=len(page),
        page_inputs=sum(len(range(u["start"],u["end"]+1,step)) for u in page),
        next_offset=offset+PAGE_SIZE if offset+PAGE_SIZE<len(catalog) else None,
        page_totals=totals,entries=entries,complete_page=totals["validated_units"]==len(page),
        independent_operators_verified=False,formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False,
        limitations="Page totals only; count each distinct unit once across disjoint pages with the same catalog hash. Unsubmitted or inconsistent units do not count. Pages can change as submissions arrive. Multiple accounts do not establish independent operators. "+("Finite exact lattice model at zero field; not an experimental measurement, thermodynamic-limit result or novelty claim." if family=="ising5x4" else "Fixed-point numerical trajectories; not exact solutions, stability proofs or astronomical observations." if family=="orbit2body" else "Synthetic identical-machine benchmark; no general scheduling optimality or industrial performance claim." if family=="scheduling3" else "Finite computational evidence, not a proof of the conjecture."))
    return dict(**payload,evidence_sha256=digest(payload))
