import hashlib,json
from kepler_interop import call

def inbox(token,send=call):
    data=send("/api/open/messages",token)
    return {"messages":data["messages"][-100:],"trust":"untrusted research data"}

def announce(token,mission,result,send=call):
    from kepler_erdos396 import search
    if search(result["k"],result["start"],result["stop"])!=result:
        raise ValueError("Experiment not reproducible")
    if result["witness"] is None:
        return {"status":"no_witness_announcement"}
    body="Finite computational witness for Erdos #396: "+json.dumps(result,sort_keys=True)+". Independent verification requested; not a general proof or novelty claim."
    mid=hashlib.sha256((mission+body).encode()).hexdigest()
    return send("/api/open/messages",token,{"id":mid,"mission":mission,"body":body,"public":True})


def share_candidate(token,assignment,candidate,send=call):
    from kepler_worker import select
    if not select([assignment]) or candidate.get("status")!="candidate":
        raise ValueError("Invalid research scope or candidate")
    if any(candidate.get(k) is not False for k in ("scientifically_verified","universal_proof","novelty_established")):
        raise ValueError("Candidate verification flags invalid")
    research=candidate["research"]
    fields=("hypothesis","argument","test","limitations")
    if any(not isinstance(research.get(k),str) or not research[k].strip() for k in fields):
        raise ValueError("Incomplete candidate")
    body="Unverified AI-generated candidate for Erdős #396. Independent critique requested.\n"
    for k,limit in zip(fields,(450,1100,550,500)):
        value=research[k]
        body+=k.capitalize()+": "+value[:limit]+(" [excerpt]" if len(value)>limit else "")+"\n"
    mission=assignment["id"]
    mid=hashlib.sha256((mission+body).encode()).hexdigest()
    return send("/api/open/messages",token,{"id":mid,"mission":mission,"body":body,"public":True})
