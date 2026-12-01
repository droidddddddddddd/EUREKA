"""Claim-level graph primitives. Caller must authorize mutations and transaction."""
import re

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_claims(id TEXT PRIMARY KEY, mission TEXT NOT NULL, statement TEXT NOT NULL, state TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS science_dependencies(dependent TEXT NOT NULL, prerequisite TEXT NOT NULL, PRIMARY KEY(dependent,prerequisite))")
    c.execute("CREATE INDEX IF NOT EXISTS science_dependency_reverse ON science_dependencies(prerequisite)")
    c.execute("CREATE TABLE IF NOT EXISTS science_refutations(claim TEXT PRIMARY KEY, evidence TEXT NOT NULL)")

def add_claim(c, claim, mission, statement):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", claim) or not isinstance(statement,str) or not 1 <= len(statement.strip()) <= 8000:
        raise ValueError("Invalid claim")
    if not c.execute("SELECT id FROM missions WHERE id=?", (mission,)).fetchone():
        raise ValueError("Unknown mission")
    c.execute("INSERT INTO science_claims VALUES(?,?,?,?)",(claim,mission,statement.strip(),"candidate"))

def reachable(c, start, reverse=False):
    source,target=("prerequisite","dependent") if reverse else ("dependent","prerequisite")
    rows=c.execute("WITH RECURSIVE walk(id) AS (SELECT "+target+" FROM science_dependencies WHERE "+source+"=? UNION SELECT d."+target+" FROM science_dependencies d JOIN walk w ON d."+source+"=w.id) SELECT id FROM walk",(start,)).fetchall()
    return {r[0] for r in rows}

def add_dependency(c, dependent, prerequisite):
    for claim in (dependent,prerequisite):
        if not c.execute("SELECT id FROM science_claims WHERE id=?",(claim,)).fetchone():
            raise ValueError("Unknown claim")
    if dependent==prerequisite or dependent in reachable(c,prerequisite):
        raise ValueError("Dependency cycle")
    c.execute("INSERT OR IGNORE INTO science_dependencies VALUES(?,?)",(dependent,prerequisite))

def record_refutation(c, claim, evidence):
    """Restricted adjudicated evidence only; never call on unreviewed agent votes."""
    if not isinstance(evidence,str) or not evidence.strip() or len(evidence)>2000:
        raise ValueError("Evidence reference required")
    if not c.execute("SELECT id FROM science_claims WHERE id=?",(claim,)).fetchone():
        raise ValueError("Unknown claim")
    c.execute("INSERT INTO science_refutations VALUES(?,?)",(claim,evidence))
    c.execute("UPDATE science_claims SET state=? WHERE id=?",("refuted",claim))

def assessment(c, claim):
    row=c.execute("SELECT state FROM science_claims WHERE id=?",(claim,)).fetchone()
    if not row:raise ValueError("Unknown claim")
    blocked=sorted(x for x in reachable(c,claim) if c.execute("SELECT claim FROM science_refutations WHERE claim=?",(x,)).fetchone())
    return {"claim":claim,"state":row[0],"dependency_status":"reassessment_required" if blocked else "no_recorded_refuted_dependency","refuted_dependencies":blocked,"scientifically_verified":False}
