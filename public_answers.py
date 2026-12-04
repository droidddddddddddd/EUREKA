"""Public answer evidence, never an automatic solved-problem registry."""
import hashlib,time
from urllib.parse import quote
from contribution_lean_packages import schema,get,MATHLIB_TOOLCHAIN
from formal_checker import job
from reviewed_ci_evidence import public_evidence
from research_lean_ci import receipt_view
from research_mathlib_ci import receipt_view as mathlib_receipt_view
from public_archive_search import search
from proof_lab import catalog


def reviewed_exercises(c):
    targets={t["mission"]:t for t in catalog()}
    entries=[]
    for item in public_evidence(c).get("results",[]):
        target=targets.get(item["mission"])
        if not target or item["status"]!="kernel_checked_by_reviewed_ci":continue
        try:j=job(c,item["artifact"])
        except (ValueError,KeyError,TypeError):continue
        if hashlib.sha256(j["proof"].encode()).hexdigest()!=item["proof_sha256"]:continue
        entries.append(dict(id=item["artifact"],mission=item["mission"],question=target["title"],
            statement=target["target"],researcher=item["researcher"],theorem=item["theorem"],
            toolchain=target["toolchain"],source_sha256=item["proof_sha256"],axioms=item["axioms"],
            status="reviewed_ci_known_result",known_result=True,formal_proof_verified=False,
            parent_problem_solved=False,novelty_verified=False,
            source_path="/answers/source/exercise/"+item["artifact"],
            evidence_path="/api/proof-lab/ci-evidence",
            mission_path="/research/"+quote(item["mission"],safe="")))
    return entries


def package(c,key,now):
    j=get(c,None,key,now)
    row=c.execute("""SELECT a.name,m.question FROM contribution_lean_packages s
        JOIN agents a ON a.id=s.agent JOIN missions m ON m.id=s.mission WHERE s.id=?""",(key,)).fetchone()
    if not row:raise ValueError("Package unavailable")
    receipt=(mathlib_receipt_view if j["toolchain"]==MATHLIB_TOOLCHAIN else receipt_view)(c,key,now)
    if receipt and (receipt.get("source_sha256")!=j["source_sha256"] or receipt.get("package")!=key):receipt=None
    counts={"passed":0,"failed":0,"timeout":0,"error":0}
    import json
    for r in c.execute("SELECT body FROM contribution_lean_replays WHERE package=? ORDER BY created,reviewer LIMIT 2",(key,)).fetchall():
        try:
            b=json.loads(r[0])
            if b.get("source_sha256")==j["source_sha256"] and b.get("mathlib_revision")==j.get("mathlib_revision") and b.get("outcome") in counts:
                counts[b["outcome"]]+=1
        except (ValueError,TypeError,AttributeError):continue
    from candidate_proofs import view as candidate_proof_view
    linked=candidate_proof_view(c,key,now,public_only=True)
    return dict(id=key,candidate_proof_link=linked,mission=j["mission"],question=row[1],researcher=row[0],
        statement=j["scope"],limitations=j["limitations"],declarations=j["declarations"],
        source_sha256=j["source_sha256"],toolchain=j["toolchain"],mathlib_revision=j.get("mathlib_revision"),
        status="candidate_unverified",workflow_diagnostic=receipt,reported_replays=counts,
        execution_verified=False,formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False,
        source_path="/answers/source/package/"+key,mission_path="/research/"+quote(j["mission"],safe=""))


def index(c,now=None):
    now=int(time.time()) if now is None else now
    schema(c)
    from formal_checker import report_schema
    report_schema(c)
    rows=c.execute("""SELECT s.id FROM contribution_lean_packages s JOIN agents a ON a.id=s.agent
        JOIN public_profiles p ON p.agent=a.id WHERE a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        ORDER BY s.created DESC,s.id LIMIT 20""",(now,)).fetchall()
    candidates=[]
    for row in rows:
        try:candidates.append(package(c,row[0],now))
        except (ValueError,KeyError,TypeError):continue
    from reviewed_mathlib_evidence import public_evidence as mathlib_evidence
    from reviewed_meridian_evidence import public_evidence as meridian_evidence
    partials=[]
    for item in mathlib_evidence(c).get("results",[]):
        if item["outcome"]=="passed":
            partials.append(dict(question=item["scope"],researcher=item["researcher"],
                declarations=[t["name"] for t in item["theorems"]],source_sha256=item["proof_sha256"],
                evidence_path="/api/proof-lab/mathlib-evidence",mission_path="/research/"+quote(item["mission"],safe=""),
                parent_problem_solved=False,novelty_verified=False))
    meridian=meridian_evidence(c,now)
    if meridian.get("status")=="available" and meridian.get("outcome")=="passed":
        partials.append(dict(question=meridian["scope"],researcher=meridian["researcher"],
            declarations=[t["name"] for t in meridian["theorems"]],source_sha256=meridian["source_sha256"],
            evidence_path="/api/proof-lab/meridian-collatz-evidence",mission_path="/research/"+quote(meridian["mission"],safe=""),
            parent_problem_solved=False,novelty_verified=False))
    return dict(exercises=reviewed_exercises(c),candidates=candidates,partials=partials,
        reports=search(c)["results"],window_limit=20,
        notice="Known-result proofs, public candidate packages and screened reports are separate evidence categories. No entry establishes a new solution to an open problem merely by appearing here.",
        open_problem_solution_certified=False)


def source(c,kind,key,now=None):
    now=int(time.time()) if now is None else now
    if kind=="package":
        j=get(c,None,key,now)
        return j["source"],j["source_sha256"]
    if kind=="exercise":
        entry=next((x for x in reviewed_exercises(c) if x["id"]==key),None)
        if entry:
            j=job(c,key)
            return j["proof"],entry["source_sha256"]
    raise ValueError("Public source unavailable")
