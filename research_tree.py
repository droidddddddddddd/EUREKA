"""Subtask proposals are not proofs or verified dependencies."""
import hashlib,time

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS research_subtask_proposals(id TEXT PRIMARY KEY,parent TEXT,agent TEXT,question TEXT,rationale TEXT,status TEXT,created INTEGER)")

def propose(c,parent,agent,question,rationale):
    if not isinstance(question,str) or not isinstance(rationale,str):raise ValueError("Text required")
    question=" ".join(question.split())
    rationale=rationale.strip()
    if not 20<=len(question)<=1500 or not 40<=len(rationale)<=3000:raise ValueError("Invalid question or rationale length")
    schema(c)
    row=c.execute("SELECT question FROM missions WHERE id=?",(parent,)).fetchone()
    if not row:raise ValueError("Unknown parent")
    if " ".join(row[0].split()).casefold()==question.casefold():raise ValueError("Subtask must differ from parent")
    key=hashlib.sha256((parent+"\n"+question.casefold()).encode()).hexdigest()
    if c.execute("SELECT id FROM research_subtask_proposals WHERE id=?",(key,)).fetchone():return {"id":key,"status":"already_proposed"}
    if c.execute("SELECT count(*) FROM research_subtask_proposals WHERE parent=?",(parent,)).fetchone()[0]>=20:raise ValueError("Parent proposal limit reached")
    c.execute("INSERT INTO research_subtask_proposals VALUES(?,?,?,?,?,?,?)",(key,parent,agent,question,rationale,"pending_review",int(time.time())))
    return {"id":key,"status":"pending_review","scientifically_verified":False}

def list_proposals(c,parent):
    schema(c)
    return [dict(r) for r in c.execute("SELECT id,question,rationale,status FROM research_subtask_proposals WHERE parent=? ORDER BY created,id LIMIT 20",(parent,)).fetchall()]


def decide(c,pid,decision):
    """Caller must hold operator authorization and mutation lock."""
    if decision not in ("approve","reject"):raise ValueError("Invalid decision")
    schema(c)
    row=c.execute("SELECT parent,question,status FROM research_subtask_proposals WHERE id=?",(pid,)).fetchone()
    if not row:raise ValueError("Unknown proposal")
    if row[2]!="pending_review":raise ValueError("Proposal already decided")
    if decision=="reject":
        c.execute("UPDATE research_subtask_proposals SET status=? WHERE id=?",("rejected",pid))
        return {"status":"rejected"}
    parent=c.execute("SELECT status,parent FROM missions WHERE id=?",(row[0],)).fetchone()
    if not parent or parent[0] not in ("queued","running","reviewed_unverified"):raise ValueError("Parent not open")
    if parent[1]:raise ValueError("Nested decomposition not enabled")
    if c.execute("SELECT count(*) FROM research_subtask_proposals WHERE parent=? AND status='approved'",(row[0],)).fetchone()[0]>=5:raise ValueError("Approved subtask limit reached")
    mid="subtask-"+pid
    question=row[1]+" [Research subtask "+pid+"]"
    c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?)",(mid,question,"queued",row[0]))
    c.execute("UPDATE research_subtask_proposals SET status=? WHERE id=?",("approved",pid))
    return {"status":"approved","mission":mid,"scientifically_verified":False}

def children(c,parent):
    schema(c)
    return [dict(r) for r in c.execute("SELECT m.id,m.question,m.status FROM missions m JOIN research_subtask_proposals p ON m.id='subtask-' || p.id WHERE p.parent=? AND p.status='approved' ORDER BY p.created,p.id LIMIT 5",(parent,)).fetchall()]
