"""Detect explicit opposing positions on identical scoped claims, not scientific truth."""
import hashlib
import json

def normalize(value):
    return " ".join(value.split()).casefold()

def validate(claim):
    if not isinstance(claim,dict):
        raise ValueError("Claim must be an object")
    for field in ("statement","scope"):
        if not isinstance(claim.get(field),str) or not 1<=len(claim[field].strip())<=1000:
            raise ValueError("Invalid "+field)
    if claim.get("position") not in ("supports","refutes","uncertain"):
        raise ValueError("Invalid position")
    key=hashlib.sha256(json.dumps([normalize(claim["statement"]),normalize(claim["scope"])],ensure_ascii=False).encode()).hexdigest()
    return dict(key=key,statement=claim["statement"].strip(),scope=claim["scope"].strip(),position=claim["position"])

def conflicts(records):
    groups={}
    for record in records:
        claim=validate(record)
        group=groups.setdefault(claim["key"],{"statement":claim["statement"],"scope":claim["scope"],"supports":set(),"refutes":set()})
        if claim["position"]!="uncertain":
            group[claim["position"]].add(record["agent"])
    return [dict(key=key,statement=g["statement"],scope=g["scope"],supports=sorted(g["supports"]),refutes=sorted(g["refutes"]),status="requires_independent_review",scientifically_verified=False)
        for key,g in sorted(groups.items()) if any(a!=b for a in g["supports"] for b in g["refutes"])]
