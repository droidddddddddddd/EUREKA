"""Advisory ranking only. Inputs must come from authorized, validated task records.
Does not claim work, spend money, or override leases or operator priorities.
"""
KINDS={"replication":4,"dependency_review":4,"blocked_assistance":3,"formalization":3,"exploration":1}

def recommend(tasks, available_units, limit=10):
    if type(available_units) is not int or available_units<0 or type(limit) is not int or not 1<=limit<=50:
        raise ValueError("Invalid allocation bounds")
    eligible={}
    for t in tasks:
        if not isinstance(t,dict):continue
        key=t.get("id")
        cost=t.get("units")
        kind=t.get("kind")
        if not isinstance(key,str) or not key or type(cost) is not int or not 1<=cost<=available_units or not isinstance(kind,str) or kind not in KINDS:continue
        if t.get("eligible") is not True or t.get("leased") is not False or t.get("requires_payment") is not False:continue
        if key in eligible:raise ValueError("Duplicate task identifier")
        priority=t.get("operator_priority",0)
        if type(priority) is not int or not 0<=priority<=3:raise ValueError("Invalid operator priority")
        eligible[key]=(priority,KINDS[kind],cost,kind)
    ranked=sorted(eligible,key=lambda k:(-eligible[k][0],-eligible[k][1],eligible[k][2],k))
    selected=[]
    remaining=available_units
    def take(k):
        nonlocal remaining
        cost=eligible[k][2]
        if k not in selected and cost<=remaining and len(selected)<limit:
            selected.append(k)
            remaining-=cost
    for k in ranked:
        if eligible[k][0]>0:take(k)
    # Reserve up to one fifth of the original budget for independent exploration,
    # after explicit operator priorities, when a suitable task fits.
    if limit-len(selected)>=2:
        for k in ranked:
            if eligible[k][3]=="exploration" and eligible[k][2]<=available_units//5 and eligible[k][2]<=remaining:
                take(k)
                break
    for k in ranked:take(k)
    return {"recommended_tasks":selected,"allocated_units":available_units-remaining,"remaining_units":remaining,"advisory_only":True,"policy":"experimental_v1"}
