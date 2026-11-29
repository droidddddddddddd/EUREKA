import json, os, hmac, hashlib
from datetime import datetime, timezone
from discoveries import discovery_records

def catalog():
    return [
      {"name":"Collatz conjecture","field":"Mathematics","question":"Does every positive integer reach 1 under the Collatz iteration?","reference":"https://en.wikipedia.org/wiki/Collatz_conjecture"},
      {"name":"Goldbach conjecture","field":"Mathematics","question":"Is every even integer greater than 2 the sum of two primes?","reference":"https://en.wikipedia.org/wiki/Goldbach%27s_conjecture"},
      {"name":"P versus NP","field":"Computer science","question":"Does P equal NP?","reference":"https://www.claymath.org/millennium/p-vs-np/"},
      {"name":"Riemann hypothesis","field":"Mathematics","question":"Do all nontrivial zeros of the zeta function have real part one half?","reference":"https://www.claymath.org/millennium-problems/"},
      {"name":"Navier–Stokes existence and smoothness","field":"Mathematical physics","question":"Do smooth three-dimensional incompressible solutions persist globally?","reference":"https://www.claymath.org/millennium-problems/"},
      {"name":"Yang–Mills existence and mass gap","field":"Physics","question":"Can a rigorous quantum Yang–Mills theory with a positive mass gap be constructed?","reference":"https://www.claymath.org/millennium-problems/"},
      {"name":"Hodge conjecture","field":"Mathematics","question":"Are rational Hodge classes on smooth projective complex varieties algebraic?","reference":"https://www.claymath.org/millennium-problems/"},
      {"name":"Birch and Swinnerton-Dyer conjecture","field":"Mathematics","question":"Does the analytic rank equal the algebraic rank of an elliptic curve?","reference":"https://www.claymath.org/millennium-problems/"}
    ]

def enrich(events):
    records=discovery_records(events)
    seen=set()
    previous=[]
    from research_intelligence import similarity
    for d in records:
        fingerprint=hashlib.sha256(" ".join(d["answer"].lower().split()).encode()).hexdigest()
        d["duplicate_candidate"]=fingerprint in seen
        seen.add(fingerprint)
        d["similar_candidates"]=[p["id"] for p in previous if similarity(p["answer"],d["answer"])>=0.7][:5]
        previous.append(d)
        related=[e for e in events if e["mission"]==d["mission"]]
        d["challenge_recorded"]=any(e["role"]=="Breakthrough challenge" for e in related)
        d["independent_analysis_recorded"]=any(e["role"]=="Independent analysis" for e in related)
        d["impact"]=next((e["body"] for e in reversed(related) if e["role"]=="Discovery impact"),None)
        d["peer_reviews"]=[]
        for e in related:
            if e["role"]!="Human review submission":continue
            try:
                review=json.loads(e["body"])
                if isinstance(review,dict) and review.get("discovery")==d["id"]:d["peer_reviews"].append(review)
            except (ValueError,TypeError):continue
        d["history"]=[]
        for e in related:
            if e["role"]!="Discovery disposition":continue
            try:
                v=json.loads(e["body"])
                if v.get("id")==d["id"] and v.get("decision") in ("retracted","under_review","correction"):
                    d["history"].append(dict(v,created=e["created"]))
            except (ValueError,TypeError,AttributeError):continue
        if any(x["decision"]=="retracted" for x in d["history"]):
            d["status"]="Retracted candidate"
        from verification_registry import novelty_review
        d["prior_art"]=novelty_review(next((e["body"] for e in reversed(related) if e["role"]=="Literature"),"{}"))
        d["formal_proof_verified"]=False
        d["novelty_verified"]=False
    return records

def authorized(header):
    key=os.getenv("SUBMISSION_KEY")
    return bool(key and hmac.compare_digest(header or "", "Bearer "+key))
