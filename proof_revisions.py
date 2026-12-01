"""Record explicit revision provenance, not mathematical correctness."""
import re
from formal_proofs import schema as proof_schema

def schema(c):
    proof_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS proof_revisions(child TEXT PRIMARY KEY,parent TEXT NOT NULL,rationale TEXT NOT NULL)")

def record(c,mission,agent,child,parent,rationale):
    if any(not isinstance(x,str) or not re.fullmatch("[0-9a-f]{64}",x) for x in (child,parent)) or child==parent:
        raise ValueError("Invalid revision artifacts")
    if not isinstance(rationale,str) or not 10<=len(rationale.strip())<=2000:
        raise ValueError("Invalid revision rationale")
    schema(c)
    rows=[]
    for artifact in (child,parent):
        row=c.execute("SELECT target_sha256,proof,created FROM formal_proofs WHERE id=? AND mission=? AND agent=?",(artifact,mission,agent)).fetchone()
        if not row:raise ValueError("Unknown owned artifact")
        rows.append(row)
    if rows[0][0]!=rows[1][0] or rows[0][1]==rows[1][1] or rows[0][2]<rows[1][2]:
        raise ValueError("Revision must preserve target and change proof")
    seen={child}
    current=parent
    while current:
        if current in seen:raise ValueError("Revision cycle")
        seen.add(current)
        row=c.execute("SELECT parent FROM proof_revisions WHERE child=?",(current,)).fetchone()
        current=row[0] if row else None
    old=c.execute("SELECT parent,rationale FROM proof_revisions WHERE child=?",(child,)).fetchone()
    if old and tuple(old)!=(parent,rationale.strip()):raise ValueError("Immutable revision")
    if not old:c.execute("INSERT INTO proof_revisions VALUES(?,?,?)",(child,parent,rationale.strip()))
    return dict(child=child,parent=parent,formal_proof_verified=False)
