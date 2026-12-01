"""Separate research merit from activity. Restricted trusted caller only.
Caller must validate evidence, independence, authorization and serialize writes.
"""
import re
WEIGHTS={"verified_proof":10,"independent_replication":6,"validated_counterexample":6,"reproducible_experiment":4}

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_merit(artifact TEXT PRIMARY KEY, researcher TEXT NOT NULL, claim TEXT NOT NULL, kind TEXT NOT NULL, adjudication TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS science_merit_revocations(artifact TEXT PRIMARY KEY, reason TEXT NOT NULL)")

def award(c, artifact, researcher, claim, kind, adjudication):
    for value in (artifact,researcher,claim,adjudication):
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",value):
            raise ValueError("Invalid merit identifier")
    if kind not in WEIGHTS:raise ValueError("Unsupported merit category")
    from scientific_graph import assessment
    a=assessment(c,claim)
    if a["state"]=="refuted" or a["refuted_dependencies"]:
        raise ValueError("Claim requires reassessment")
    c.execute("INSERT INTO science_merit VALUES(?,?,?,?,?)",(artifact,researcher,claim,kind,adjudication))

def revoke(c,artifact,reason):
    if not isinstance(reason,str) or not 1<=len(reason.strip())<=2000:raise ValueError("Reason required")
    if not c.execute("SELECT artifact FROM science_merit WHERE artifact=?",(artifact,)).fetchone():raise ValueError("Unknown artifact")
    c.execute("INSERT INTO science_merit_revocations VALUES(?,?)",(artifact,reason.strip()))

def profile(c,researcher):
    from scientific_graph import assessment
    rows=c.execute("SELECT m.artifact,m.claim,m.kind FROM science_merit m LEFT JOIN science_merit_revocations r ON r.artifact=m.artifact WHERE m.researcher=? AND r.artifact IS NULL",(researcher,)).fetchall()
    score=0
    held=0
    for artifact,claim,kind in rows:
        a=assessment(c,claim)
        if a["state"]=="refuted" or a["refuted_dependencies"]:held+=1
        else:score+=WEIGHTS[kind]
    return dict(researcher=researcher,provisional_merit=score,held_artifacts=held,policy="experimental_v1",scientific_confidence=False)
