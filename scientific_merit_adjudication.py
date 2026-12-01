"""Internal trusted service. Caller must authenticate reviewer, validate artifact
and independence, and wrap writes in a serialized transaction. No public award API."""
import scientific_reputation as merit
import re

CATEGORIES={("formal_check","supports"):"verified_proof",
            ("replication","supports"):"independent_replication",
            ("experiment","supports"):"reproducible_experiment"}

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_merit_decisions(id TEXT PRIMARY KEY, evidence TEXT UNIQUE NOT NULL, reviewer TEXT NOT NULL, rationale TEXT NOT NULL)")

def approve(c,decision,evidence,reviewer,rationale):
    for value in (decision,evidence,reviewer):
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",value):
            raise ValueError("Invalid identifier")
    if not isinstance(rationale,str) or not 20<=len(rationale.strip())<=4000:
        raise ValueError("Document verification rationale")
    row=c.execute("SELECT claim,artifact,researcher,kind,outcome FROM science_evidence WHERE id=?",(evidence,)).fetchone()
    if not row:raise ValueError("Unknown evidence")
    claim,artifact,researcher,kind,outcome=row
    if reviewer==researcher:raise ValueError("Self adjudication prohibited")
    category=CATEGORIES.get((kind,outcome))
    if not category:raise ValueError("Evidence not eligible for this award path")
    merit.award(c,artifact,researcher,claim,category,decision)
    c.execute("INSERT INTO science_merit_decisions VALUES(?,?,?,?)",(decision,evidence,reviewer,rationale.strip()))
    return dict(artifact=artifact,category=category,provisional_points=merit.WEIGHTS[category],scientific_confidence=False)
