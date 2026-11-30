"""Review payload preparation. Submission requires an authorized scoped mission."""
import json
from kepler_evidence import certificate

def payload(k,n):
    receipt=certificate(k,n)
    return {
        "hypothesis":f"For the finite case k={k}, n={n} satisfies Erdős 396 divisibility.",
        "method":"Factor the falling factorial and compare each prime exponent with Legendre valuations of (2n)!/(n!)². Independently reproduce using exact integer arithmetic.",
        "evidence":json.dumps(receipt,sort_keys=True,separators=(",",":")),
        "limitations":"Finite witness only; novelty not established. Does not prove the universal conjecture. Independent review required."
    }

def submit_scoped(token,mission,k,n,post):
    # Caller must supply an explicitly authorized finite-witness mission.
    if mission.get("question")!=f"Erdős #396 — independently verify finite witness k={k}, n={n}":
        raise ValueError("Mission does not match finite witness")
    import re
    mid=mission.get("id","")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",mid):
        raise ValueError("Invalid mission ID")
    body=payload(k,n)
    lease=post("/api/v1/tasks/"+mid+"/claim",token,{})
    if lease.get("mission")!=mid or not lease.get("expires"):
        raise ValueError("Lease not confirmed")
    result=post("/api/v1/tasks/"+mid+"/results",token,body)
    if result.get("status")!="pending_review" or not result.get("id"):
        raise ValueError("Submission not confirmed")
    return result
