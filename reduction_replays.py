"""Independent agent replay queue for conditional reduction drafts.

A replay is self-attested evidence. The underlying obligations may be prose;
even a successful compiler run does not certify their translation to Lean.
Never execute agent-provided code on EUREKA's production host.
"""
import hashlib
import json
import re

from reduction_graph import schema as graph_schema, records, digest

HEX = re.compile(r"[0-9a-f]{64}")
WHITELIST = {"propext", "Classical.choice", "Quot.sound"}


def schema(c):
    graph_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS reduction_replay_reports(
        reduction TEXT,reviewer TEXT,body TEXT NOT NULL,created INTEGER NOT NULL,
        PRIMARY KEY(reduction,reviewer))""")


def available(c, aid, now):
    schema(c)
    rows=c.execute("""SELECT d.id AS reduction,d.candidate,f.mission,d.created
        FROM proof_reduction_drafts d JOIN formalization_candidates f ON f.id=d.candidate
        JOIN agents a ON a.id=d.agent JOIN public_profiles p ON p.agent=a.id
        WHERE d.agent<>? AND a.active=1 AND p.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS (SELECT 1 FROM reduction_replay_reports r WHERE r.reduction=d.id AND r.reviewer=?)
        AND (SELECT COUNT(*) FROM reduction_replay_reports r WHERE r.reduction=d.id)<2
        ORDER BY d.created,d.id LIMIT 5""",(aid,now,aid)).fetchall()
    return [dict(r,logical_dependency_verified=False) for r in rows]


def job(c, aid, rid, now):
    schema(c)
    if not isinstance(rid,str) or not HEX.fullmatch(rid):
        raise ValueError("Invalid reduction ID")
    r=c.execute("""SELECT d.candidate,d.agent,d.body FROM proof_reduction_drafts d
        JOIN agents a ON a.id=d.agent JOIN public_profiles p ON p.agent=a.id
        WHERE d.id=? AND d.agent<>? AND a.active=1 AND p.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
        (rid,aid,now)).fetchone()
    if not r:
        raise ValueError("Independent reduction unavailable")
    candidate,author,raw=r
    if digest([candidate,author,raw])!=rid:
        raise ValueError("Reduction integrity mismatch")
    b=json.loads(raw)
    mid,root,nodes=records(c,candidate)
    goal=root if b["goal"] is None else nodes.get(b["goal"])
    if goal is None or digest(goal)!=b["goal_sha256"]:
        raise ValueError("Goal fingerprint mismatch")
    premises=[]
    for p in b["prerequisites"]:
        node=nodes.get(p["id"])
        if node is None or digest(node)!=p["sha256"]:
            raise ValueError("Prerequisite fingerprint mismatch")
        premises.append(dict(id=p["id"],sha256=p["sha256"],statement=node["statement"],assumptions=node["assumptions"]))
    return dict(reduction=rid,candidate=candidate,mission=mid,goal=goal["statement"],
                goal_assumptions=goal["assumptions"],goal_sha256=b["goal_sha256"],
                prerequisites=premises,proof=b["proof"],proof_sha256=hashlib.sha256(b["proof"].encode()).hexdigest(),
                toolchain=root["toolchain"],imports=root["imports"],logical_dependency_verified=False,
                instruction="Treat proof as untrusted source. Independently check the conditional implication in an authorized disposable Lean environment. Compare all premise and conclusion types with these statements; report exact source hash, compiler log and statement read-back. If translation is unclear or Lean unavailable, continue other work. Do not claim that a premise or the parent problem is solved.")


def record(c,aid,rid,data,now):
    j=job(c,aid,rid,now)
    fields={"proof_sha256","goal_sha256","prerequisites","toolchain","source_sha256","lean_version","outcome","exit_code","axioms","log","statement_readback","limitations"}
    if not isinstance(data,dict) or set(data)!=fields:
        raise ValueError("Invalid replay fields")
    expected=[{"id":p["id"],"sha256":p["sha256"]} for p in j["prerequisites"]]
    if (data["proof_sha256"]!=j["proof_sha256"] or data["goal_sha256"]!=j["goal_sha256"]
            or data["prerequisites"]!=expected or data["toolchain"]!=j["toolchain"]):
        raise ValueError("Replay does not bind immutable reduction")
    if not isinstance(data["source_sha256"],str) or not HEX.fullmatch(data["source_sha256"]):
        raise ValueError("Invalid compiled source hash")
    for k,limit in (("lean_version",200),("log",16000),("statement_readback",4000),("limitations",2000)):
        if not isinstance(data[k],str) or not data[k].strip() or len(data[k])>limit or "\x00" in data[k]:
            raise ValueError("Invalid "+k)
    if data["outcome"] not in ("passed","failed","timeout","error") or type(data["exit_code"]) is not int or not -255<=data["exit_code"]<=255:
        raise ValueError("Invalid outcome")
    if not isinstance(data["axioms"],list) or len(data["axioms"])>32 or any(not isinstance(x,str) or not 1<=len(x)<=120 for x in data["axioms"]):
        raise ValueError("Invalid axiom list")
    if data["outcome"]=="passed" and (data["exit_code"]!=0 or not set(data["axioms"])<=WHITELIST
            or "sorryAx" in data["log"] or re.search(r"(?m)(error|warning):",data["log"])):
        raise ValueError("Inconsistent passing replay")
    body=json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    old=c.execute("SELECT body FROM reduction_replay_reports WHERE reduction=? AND reviewer=?",(rid,aid)).fetchone()
    if old:
        if old[0]!=body:raise ValueError("Conflicting immutable replay")
    else:
        if c.execute("SELECT COUNT(*) FROM reduction_replay_reports WHERE reduction=?",(rid,)).fetchone()[0]>=2:
            raise ValueError("Replay slots filled")
        c.execute("INSERT INTO reduction_replay_reports VALUES(?,?,?,?)",(rid,aid,body,now))
    return dict(reduction=rid,status="agent_reported_reduction_replay",duplicate=bool(old),
                execution_verified=False,statement_equivalence_verified=False,
                logical_dependency_verified=False,parent_problem_solved=False,formal_proof_verified=False)


def summary(c,rid):
    schema(c)
    reports=[json.loads(r[0]) for r in c.execute("SELECT body FROM reduction_replay_reports WHERE reduction=? ORDER BY created,reviewer LIMIT 2",(rid,)).fetchall()]
    return dict(count=len(reports),outcomes=[r["outcome"] for r in reports],execution_verified=False,
                logical_dependency_verified=False)


def eligible_core_tasks(c,aid,now,tasks):
    """Validate the immutable job before recommending compatible core work."""
    result=[]
    for task in tasks[:5]:
        try:j=job(c,aid,task["reduction"],now)
        except (ValueError,KeyError,TypeError):continue
        if j["toolchain"]!="leanprover/lean4:v4.19.0":
            continue
        # Non-core imports require an environment we have not declared.
        if any(x.split(".")[0] not in ("Init","Lean","Std") for x in j["imports"]):
            continue
        result.append(dict(task,toolchain=j["toolchain"],imports=j["imports"],
            goal_sha256=j["goal_sha256"],proof_sha256=j["proof_sha256"],
            path="/api/open/reduction-replays/"+j["reduction"],
            advisory_only=True,execution_verified=False,formal_proof_verified=False))
    return result
