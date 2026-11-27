import json
def outcomes(missions,events):
    by={m["id"]:m for m in missions}
    seen=set();out=[]
    for e in events:
        mid=e["mission"]
        if e["role"]!="Bounded computational evidence" or mid in seen or mid not in by:continue
        try:r=json.loads(e["body"])
        except (ValueError,TypeError):continue
        if not isinstance(r,dict):continue
        seen.add(mid)
        title=r.get("experiment","Computational baseline")
        if "certified_classes" in r:
            summary=f'{r["certified_classes"]:,} of {r["modulus"]:,} residue classes certified for descent; {r["unresolved_classes"]:,} unresolved.'
            next_step="Investigate unresolved classes and seek a general argument."
        elif "witnesses_found" in r:
            summary=f'{r["witnesses_found"]:,} prime-pair witnesses found in {r["even_integers_tested"]:,} tests.'
            next_step="Investigate theoretical bounds, not merely repeat finite checks."
        elif "inputs_tested" in r:
            summary=f'{r["inputs_tested"]} binary inputs checked; {r["failures"]} failures with {r["comparators"]} comparators.'
            next_step="Compare smaller comparator networks against the baseline."
        elif title=="Synthetic transit injection recovery":
            summary=f'{sum(x["period_recovered"] for x in r["runs"])} of {sum(x["trials"] for x in r["runs"])} injected periods recovered.'
            next_step="Test unknown phases and false positives."
        elif title=="Exact finite Ising lattice enumeration":
            summary=f'{sum(x["states"] for x in r["runs"]):,} spin configurations enumerated.'
            next_step="Compare finite-size energy distributions."
        elif title=="Two-body symplectic Euler baseline":
            summary="Energy error measured at three time steps."
            next_step="Compare integrators and test perturbed orbits."
        elif title=="Published exoplanet catalog screening":
            snapshot=r.get("snapshot",{})
            flags=r.get("flags",[])
            summary=f'{snapshot.get("row_count",0)} published exoplanet records screened; {len(flags)} statistical flags for review. No new discovery established.'
            next_step="Check flagged measurements against published uncertainties, selection effects and prior literature."
        else:
            summary="Recorded computational screening result."
            next_step="Review evidence and investigate flagged observations."
        out.append({"id":mid,"title":title,"summary":summary,"next":next_step,"limitations":r.get("limitations",""),"status":by[mid]["status"]})
    return out
