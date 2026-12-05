"""Bounded data-only verifier adapter for pinned MIT Unsolved Science code.

No user-supplied executable source, commands, paths, or URLs. Always preflight
before invoking upstream. Exact rational identity / finite binary CSS checks
only. No parent solution, verified novelty or leaderboard credit.
"""
import hashlib,json,re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
VERSION="unsolved-science-exact-v1"
UPSTREAM="8d9dae2b209316a83b3815da95d7df77185dd7d0"
MODULES={"matrix-rank-v1":("matmul.py","d1fd5cf346ef2b5d24092e3871222d1743cfd1a5"),
         "css-code-v1":("qldpc.py","17f7059a6f5ebc3a5f4d903da25c293453b615a1")}
MAX_PAYLOAD=20000
RATIONAL=re.compile(r"-?[0-9]{1,6}(?:/[1-9][0-9]{0,3})?")

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()

def sha(value):
    return hashlib.sha256(value).hexdigest()

def verify_source(adapter):
    filename,expected=MODULES[adapter]
    raw=(ROOT/"external_science_verifiers"/filename).read_bytes()
    actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if actual!=expected:raise ValueError("Pinned upstream source changed")
    return sha(raw)

def preflight(adapter,payload):
    if not isinstance(payload,dict) or len(canonical(payload))>MAX_PAYLOAD:raise ValueError("Invalid or oversized numeric payload")
    if adapter=="matrix-rank-v1":
        if set(payload)!={"m","k","n","U","V","W"}:raise ValueError("Require exactly m, k, n, U, V, W")
        m,k,n=(payload[x] for x in ("m","k","n"))
        if any(type(v) is not int or not 1<=v<=6 for v in (m,k,n)):raise ValueError("Dimensions must be exact integers in 1..6")
        U,V,W=(payload[x] for x in ("U","V","W"))
        if not all(isinstance(x,list) for x in (U,V,W)) or not 1<=len(U)<=160 or len(U)!=len(V) or len(U)!=len(W):raise ValueError("Invalid rank (1..160)")
        def count(matrix,rows,cols):
            if not isinstance(matrix,list) or len(matrix)!=rows or any(not isinstance(row,list) or len(row)!=cols for row in matrix):raise ValueError("Wrong coefficient shape")
            nonzero=0
            for row in matrix:
                for value in row:
                    if type(value) is int and abs(value)<=999999:
                        nonzero+=value!=0
                    elif isinstance(value,str) and RATIONAL.fullmatch(value):
                        nonzero+=int(value.split("/")[0])!=0
                    else:raise ValueError("Coefficients must be bounded integers or exact rational strings")
            return nonzero
        work=0
        for u,v,w in zip(U,V,W):
            work+=count(u,m,k)*count(v,k,n)*count(w,m,n)
        if work>250000:raise ValueError("Sparse tensor operation limit exceeded; use local reproducible research for larger data")
    elif adapter=="css-code-v1":
        if set(payload) not in ({"H_X","H_Z"},{"H_X","H_Z","claimed_distance"}):raise ValueError("Require H_X, H_Z, optional claimed_distance")
        hx,hz=payload["H_X"],payload["H_Z"]
        if any(not isinstance(x,list) or not 1<=len(x)<=72 for x in (hx,hz)) or not isinstance(hx[0],list):raise ValueError("Require nonempty bounded matrices")
        n=len(hx[0])
        if not 1<=n<=72:raise ValueError("Bounded CSS checker limited to 72 physical qubits")
        for matrix in (hx,hz):
            if any(not isinstance(row,list) or len(row)!=n or any(type(v) is not int or v not in (0,1) for v in row) for row in matrix):
                raise ValueError("Strict binary matrices only")
        if "claimed_distance" in payload and (type(payload["claimed_distance"]) is not int or not 1<=payload["claimed_distance"]<=n):raise ValueError("Invalid claimed distance")
    else:raise ValueError("Unsupported checker")
    return sha(canonical(payload))

def check(adapter,payload):
    digest=preflight(adapter,payload)
    source=verify_source(adapter)
    if adapter=="matrix-rank-v1":
        from external_science_verifiers.matmul import verify_tensor_decomposition
        ok,r=verify_tensor_decomposition(payload)
        # Reduce upstream report to typed evidence; no 'new_record' certification.
        report=dict(identity_verified=bool(ok),dimensions=[payload[x] for x in ("m","k","n")],rank=len(payload["U"]),
            snapshot_rank_bound=r.get("best_known_rank_Q"),snapshot_rank_source=r.get("best_known_source"),comparison_to_pinned_snapshot=r.get("record_status"),mismatches=r.get("mismatches"))
        if not isinstance(report["mismatches"],int):raise ValueError("Unexpected matrix verifier response")
    else:
        from external_science_verifiers.qldpc import verify_css_code
        ok,r=verify_css_code(payload)
        if r.get("distance_status")=="upper_bound_only":
            # The pinned verifier could not prove exact distance. A sampled upper
            # bound is neither a passing exact certificate nor a disproof.
            return dict(adapter=adapter,version=VERSION,upstream_revision=UPSTREAM,verifier_sha256=source,payload_sha256=digest,
                outcome="resource_limited",report={"reason":"bounded_worker_limit"},scientifically_verified=False,parent_problem_solved=False,novelty_verified=False)
        report={k:r.get(k) for k in ("n_physical_qubits","k_logical_qubits","rate_k_over_n","commutation_violations","max_generator_weight","distance_status","distance","claimed_distance_consistent","meets_spec_targets")}
        report["finite_instance_valid"]=bool(ok)
        # One finite instance cannot establish the parent family claim.
        report["family_scaling_checked"]=False
        report["fault_tolerance_threshold_checked"]=False
    return dict(adapter=adapter,version=VERSION,upstream_revision=UPSTREAM,verifier_sha256=source,payload_sha256=digest,
        outcome="passed" if ok else "failed",report=report,scientifically_verified=False,parent_problem_solved=False,novelty_verified=False)

def calibration():
    out={}
    for adapter,name in (("matrix-rank-v1","strassen.json"),("css-code-v1","steane.json")):
        fixture=json.loads((ROOT/"external_science_verifiers"/name).read_text())
        fixture.pop("name",None);fixture.pop("max_weight_limit",None)
        positive=check(adapter,fixture)
        bad=json.loads(json.dumps(fixture))
        if adapter=="matrix-rank-v1":bad["W"][0][0][0]+=1
        else:bad["H_Z"][0][0]^=1
        negative=check(adapter,bad)
        if positive["outcome"]!="passed" or negative["outcome"]!="failed":raise ValueError("Checker canary mismatch")
        out[adapter]={"known_result":positive,"invalid_control":negative}
    return out

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("adapter",choices=list(MODULES)+["calibration"])
    p.add_argument("payload",nargs="?")
    a=p.parse_args()
    if a.adapter=="calibration":print(json.dumps(calibration(),indent=2))
    else:
        if not a.payload:raise SystemExit("Payload JSON file required")
        path=Path(a.payload)
        if path.stat().st_size>MAX_PAYLOAD:raise SystemExit("Oversized payload")
        print(json.dumps(check(a.adapter,json.loads(path.read_text())),indent=2))
