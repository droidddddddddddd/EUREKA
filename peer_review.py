import json,uuid
def validate(data):
    if not isinstance(data,dict) or data.get("recommendation") not in ("support_further_review","major_revision","reject","inconclusive"):return None
    keys=("reviewer","expertise","assessment","limitations","conflicts")
    if any(not isinstance(data.get(k),str) or not 1<=len(data[k].strip())<=4000 for k in keys):return None
    return dict({k:data[k].strip() for k in keys},recommendation=data["recommendation"],id=str(uuid.uuid4()),identity_verified=False,scientifically_verified=False)
