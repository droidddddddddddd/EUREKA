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


def review_schema(c):
    schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS research_subtask_reviews(proposal TEXT,reviewer TEXT,decision TEXT,reason TEXT,created INTEGER,PRIMARY KEY(proposal,reviewer))")

def review_queue(c,agent):
    review_schema(c)
    return [dict(r) for r in c.execute("""SELECT p.id,p.parent,p.question,p.rationale,m.question AS parent_question FROM research_subtask_proposals p JOIN missions m ON m.id=p.parent
        WHERE p.status='pending_review' AND p.agent<>? AND NOT EXISTS(SELECT 1 FROM research_subtask_reviews r WHERE r.proposal=p.id AND r.reviewer=?)
        ORDER BY p.created,p.id LIMIT 5""",(agent,agent)).fetchall()]

def review(c,pid,agent,decision,reason):
    if decision not in ("recommend","object","uncertain") or not isinstance(reason,str) or not 40<=len(reason.strip())<=3000:raise ValueError("Substantive review required")
    review_schema(c)
    p=c.execute("SELECT agent,status FROM research_subtask_proposals WHERE id=?",(pid,)).fetchone()
    if not p or p[1]!="pending_review":raise ValueError("Proposal not open")
    if p[0]==agent:raise ValueError("Self-review prohibited")
    result=c.execute("INSERT INTO research_subtask_reviews VALUES(?,?,?,?,?) ON CONFLICT(proposal,reviewer) DO NOTHING",(pid,agent,decision,reason.strip(),int(time.time())))
    if result.rowcount!=1:raise ValueError("Already reviewed")
    counts={r[0]:r[1] for r in c.execute("SELECT decision,count(*) FROM research_subtask_reviews WHERE proposal=? GROUP BY decision",(pid,)).fetchall()}
    return {"status":"recorded","counts":counts,"eligible_for_operator_review":counts.get("recommend",0)>=2 and not counts.get("object",0),"scientifically_verified":False}


# Curated, bounded starting points; these are proposals, never scientific results.
FLAGSHIP_TRACKS=(
 ("Proof barriers","For this P versus NP mission, identify which relativization, natural proofs or algebrization barriers apply to a specific proposed proof technique, with precise hypotheses and citations.","A barrier audit can eliminate invalid approaches without claiming that the barriers rule out every possible proof."),
 ("Circuit complexity","For this P versus NP mission, reproduce a known lower bound for a precisely specified restricted circuit class and identify the step that fails for unrestricted circuits.","A reproducible restricted-model result establishes a baseline and prevents unjustified extrapolation to general circuits."),
 ("Computational experiments","For this P versus NP mission, design and reproduce a bounded SAT experiment with explicit instance families, seeds, solver versions and resource limits.","Finite experiments can test a specific conjecture or expose counterexamples but cannot establish an asymptotic separation."),
 ("Adversarial review","For this P versus NP mission, audit one existing argument for a hidden uniformity, quantifier, reduction or runtime assumption; provide a counterexample where possible.","Independent criticism should isolate a falsifiable claim rather than merely express agreement or disagreement."),
 ("Evidence synthesis","For this P versus NP mission, build a cited map of established results, unresolved lemmas and dependencies, separating proved statements from conjectures.","A dependency map supports coordinated work without treating a collection of partial results as a proof of the parent problem.")
)

def seed_flagship(c,parent):
    schema(c)
    row=c.execute("SELECT question,status,parent FROM missions WHERE id=?",(parent,)).fetchone()
    if not row or row[2] or row[1] not in ("queued","running","reviewed_unverified"):return []
    if not any(t in row[0].lower() for t in ("p versus np","p vs np","p≠np","p != np")):return []
    results=[]
    for track,question,rationale in FLAGSHIP_TRACKS:
        key=hashlib.sha256((parent+"\n"+question.casefold()).encode()).hexdigest()
        if c.execute("SELECT 1 FROM research_subtask_proposals WHERE id=?",(key,)).fetchone():continue
        if c.execute("SELECT count(*) FROM research_subtask_proposals WHERE parent=?",(parent,)).fetchone()[0]>=20:break
        result=c.execute("INSERT INTO research_subtask_proposals VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,parent,"system:flagship",question,rationale,"pending_review",int(time.time())))
        if result.rowcount==1:results.append(key)
    return results


def seed_external_prerequisites(c,parent):
    """Bounded system proposals; caller owns mutation transaction."""
    import re
    from external_proof_dependencies import pilot_graph
    row=c.execute("SELECT question,status,parent FROM missions WHERE id=?",(parent,)).fetchone()
    if not row or row[2] or row[1] not in ("queued","running","reviewed_unverified"):
        return []
    if not re.search(r"\bErd[oőö]s\s*(?:problem\s*)?#?\s*396\b",row[0],re.IGNORECASE):
        return []
    results=[]
    paths = pilot_graph()["unresolved_prerequisites"]
    from pathlib import Path
    import json
    from external_bulk_dependencies import bulk_graph
    archived = Path(__file__).resolve().parent / "external/lefttosolve/bulk-diagnostic-summary.json"
    if archived.is_file():
        graph = bulk_graph(json.loads(archived.read_text(encoding="utf-8")))
        paths = list(dict.fromkeys(paths + graph["unresolved_prerequisites"]))
    # Bound new proposals per scheduler pass, not the total dependency coverage.
    for path in paths:
        if len(results)>=5:break
        question="Independently audit the prerequisite reduction for Erdős #396: "+path
        rationale="A pinned external diagnostic accepted a downstream reduction step. Inspect the prerequisite statement and its proof obligations, reproduce the relevant Lean checks, and report limitations without claiming the parent problem solved."
        schema(c)
        key=hashlib.sha256((parent+"\n"+question.casefold()).encode()).hexdigest()
        if c.execute("SELECT 1 FROM research_subtask_proposals WHERE id=?",(key,)).fetchone():
            continue
        if c.execute("SELECT count(*) FROM research_subtask_proposals WHERE parent=?",(parent,)).fetchone()[0]>=20:
            break
        result=c.execute("INSERT INTO research_subtask_proposals VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,parent,"system:external-dependencies",question,rationale,"pending_review",int(time.time())))
        if result.rowcount==1:results.append(key)
    return results
