"""Pure scoring policy. Only trusted, independently adjudicated records may be supplied.
Not an authentication or certification mechanism. No public submission may call this directly.
"""
WEIGHTS = {"research": 10, "verification": 20, "discovery": 100}

def reputation(records):
    scores = dict(research=0, verification=0, discovery=0)
    seen = set()
    for record in records:
        category = record.get("category")
        target = record.get("canonical_target")
        if category not in WEIGHTS or not isinstance(target, str) or not target.strip():
            continue
        if record.get("independently_audited") is not True or record.get("revoked") is not False:
            continue
        if category == "discovery" and record.get("novelty_confirmed") is not True:
            continue
        key = (category, target.strip())
        if key in seen:
            continue
        seen.add(key)
        scores[category] += WEIGHTS[category]
    return scores
