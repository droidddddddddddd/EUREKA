import json,hashlib
def summarize(question,events):
    records={e["role"]:e["body"] for e in events}
    def parsed(role):
        try:
            v=json.loads(records.get(role,"{}"))
            return v if isinstance(v,dict) else {}
        except (ValueError,TypeError):return {}
    v=parsed("Verification"); s=parsed("Symbolic verification")
    digest=v.get("sha256")
    actual=hashlib.sha256(json.dumps({k:x for k,x in v.items() if k!="sha256"},sort_keys=True,separators=(",",":")).encode()).hexdigest()
    integrity=bool(digest and digest==actual)
    from engine import approved_benchmark
    checked=approved_benchmark(question) and integrity and v.get("checks_passed") is True
    return {"checked":checked,"integrity":integrity,"answer":"For a uniformly random unit vector in dimension d, the scaled coordinate has mean zero, variance one and fourth moment 3d/(d+2). Its distribution is not exactly Gaussian at finite dimension; it approaches a standard normal as dimension grows." if checked else None,"moments":v.get("exact_even_moments",{}),"runs":v.get("replications",[]),"symbolic":s,"review":records.get("Reviewer"),"literature":parsed("Literature"),"formal":False,"novelty":False}
