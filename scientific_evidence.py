"""Evidence metadata, not certification. Trusted caller resolves artifacts and authorization."""
import re
from scientific_graph import assessment

KINDS={"replication","formal_check","counterexample","literature","experiment"}
OUTCOMES={"supports","challenges","inconclusive"}

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_evidence(id TEXT PRIMARY KEY, claim TEXT NOT NULL, artifact TEXT NOT NULL, researcher TEXT NOT NULL, kind TEXT NOT NULL, outcome TEXT NOT NULL, UNIQUE(claim,artifact))")

def record(c, evidence_id, claim, artifact, researcher, kind, outcome):
    for value in (evidence_id,claim,artifact,researcher):
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",value):
            raise ValueError("Invalid evidence identifier")
    if kind not in KINDS or outcome not in OUTCOMES:
        raise ValueError("Invalid evidence classification")
    assessment(c,claim)
    c.execute("INSERT INTO science_evidence VALUES(?,?,?,?,?,?)",(evidence_id,claim,artifact,researcher,kind,outcome))

def profile(c,claim):
    result=assessment(c,claim)
    rows=c.execute("SELECT researcher,kind,outcome FROM science_evidence WHERE claim=?",(claim,)).fetchall()
    counts={kind:{outcome:0 for outcome in sorted(OUTCOMES)} for kind in sorted(KINDS)}
    for researcher,kind,outcome in rows:
        counts[kind][outcome]+=1
    result.update(evidence_counts=counts,distinct_reporter_count=len({r[0] for r in rows}),
                  independence_verified=False,confidence_probability=None,
                  confidence_status="not_calibrated",
                  challenge_present=any(r[2]=="challenges" for r in rows))
    return result
