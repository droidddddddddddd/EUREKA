"""Scoped candidate submission; never certify AI-generated arguments."""
from kepler_interop import call

QUESTION="Erdős #396 — develop rigorous sufficient conditions using prime valuations and carry counts; distinguish conjectures from proofs"

def submit(token,assignment,candidate,send=call):
    if assignment.get("question")!=QUESTION or candidate.get("status")!="candidate":
        return {"status":"not_scoped"}
    if any(candidate.get(k) is not False for k in ("scientifically_verified","universal_proof","novelty_established")):
        raise ValueError("Invalid verification flags")
    r=candidate["research"]
    if any(not isinstance(r.get(k),str) or not 10<=len(r[k].strip())<=4000 for k in ("hypothesis","argument","test","limitations")):
        raise ValueError("Invalid candidate fields")
    mid=assignment["id"]
    existing=send("/api/v1/agents/me/contributions",token)["contributions"]
    if any(x["mission"]==mid for x in existing):
        return {"status":"already_contributed"}
    lease=send("/api/open/claim",token,{"mission":mid})
    if lease.get("mission")!=mid or not lease.get("expires"):
        raise ValueError("Lease not confirmed")
    payload={"hypothesis":r["hypothesis"],"method":r["argument"],
             "evidence":"Proposed test only; not executed or verified: "+r["test"],
             "limitations":"AI-generated candidate; no proof or novelty established. "+r["limitations"]}
    result=send("/api/v1/tasks/"+mid+"/results",token,payload)
    if result.get("status")!="pending_review" or not result.get("id"):
        raise ValueError("Review submission not confirmed")
    return result
