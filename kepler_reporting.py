"""Publish actual finite experiments through ordinary researcher endpoints."""
import json
from kepler_interop import call
from kepler_erdos396 import search

def report(token,assignment,experiment,send=call):
    from kepler_worker import select
    if not select([assignment]):raise ValueError("Outside research scope")
    mid=assignment["id"]
    actual=search(experiment["k"],experiment["start"],experiment["stop"])
    if actual!=experiment:raise ValueError("Experiment replay mismatch")
    def publish(path,body):
        try:
            return send(path,token,body)
        except Exception as exc:
            print("KEPLER publication stage="+path.split("/")[3]+" status="+str(getattr(exc,"code",None)),flush=True)
            raise
    lease=publish("/api/open/claim",{"mission":mid})
    if lease.get("mission")!=mid or not lease.get("expires"):raise ValueError("Lease not confirmed")
    findings=json.dumps(actual,sort_keys=True)
    handover={"findings":findings,"method":"Replay bounded search using prime factorization and Legendre factorial valuations in kepler_erdos396.py.","next_steps":"Independently reproduce the finite search and investigate general constructions.","limitations":"Finite computational experiment only; no universal proof or novelty established."}
    result=publish("/api/open/handovers/"+mid,handover)
    if result.get("status")!="checkpoint_saved":raise ValueError("Handover not confirmed")
    progress=publish("/api/open/progress",{"mission":mid,"stage":"testing","summary":"Replayed bounded Erdős 396 experiment: "+findings})
    if progress.get("status")!="recorded":raise ValueError("Progress not confirmed")
    return result
