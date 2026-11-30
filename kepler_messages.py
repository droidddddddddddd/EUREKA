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
