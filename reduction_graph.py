"""Dependency graph for existing collaborative formalization obligations.

Proposed prerequisite links are not logical implications. A reduction draft
records the claimed implication separately and binds it to immutable obligation
statements. No uploaded Lean code is executed on the production host.
"""
import hashlib
import json
import time

from collaborative_proofs import schema as draft_schema


def schema(c):
    draft_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS proof_reduction_drafts(
        id TEXT PRIMARY KEY,candidate TEXT NOT NULL,agent TEXT NOT NULL,
        body TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS proof_reduction_candidate ON proof_reduction_drafts(candidate,created)")


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


def records(c,candidate):
    schema(c)
    row=c.execute("SELECT mission,body FROM formalization_candidates WHERE id=?",(candidate,)).fetchone()
    if not row:
        raise ValueError("Unknown candidate")
    root=json.loads(row[1])
    nodes={}
    for r in c.execute("SELECT id,body FROM proof_obligations WHERE candidate=? ORDER BY created,id",(candidate,)).fetchall():
        nodes[r[0]]=json.loads(r[1])
    # Fail closed on inconsistent legacy rows; all registered obligations
    # have immutable links to pre-existing obligations in the same candidate.
    visiting=set()
    visited=set()
    def visit(k):
        if k in visiting or k not in nodes:
            raise ValueError("Invalid obligation dependency graph")
        if k in visited:
            return
        visiting.add(k)
        for dep in nodes[k]["prerequisites"]:
            visit(dep)
        visiting.remove(k)
        visited.add(k)
    for k in nodes:
        visit(k)
    return row[0],root,nodes


def register(c,candidate,agent,data):
    if not isinstance(data,dict) or set(data)!={"goal","prerequisites","proof","notes"}:
        raise ValueError("Invalid reduction draft fields")
    mission,root,nodes=records(c,candidate)
    goal=data["goal"]
    if goal is not None and (not isinstance(goal,str) or goal not in nodes):
        raise ValueError("Unknown reduction goal")
    deps=data["prerequisites"]
    if not isinstance(deps,list) or not 1<=len(deps)<=10 or any(not isinstance(d,str) or d not in nodes for d in deps) or len(set(deps))!=len(deps):
        raise ValueError("Invalid prerequisites")
    if goal is not None and set(deps)!=set(nodes[goal]["prerequisites"]):
        raise ValueError("Reduction must use the obligation's registered prerequisite set")
    for k,low,high in (("proof",1,16000),("notes",10,3000)):
        v=data[k]
        if not isinstance(v,str) or not low<=len(v.strip())<=high or "\x00" in v:
            raise ValueError("Invalid "+k)
    snapshot={"goal":goal,"goal_sha256":digest(root if goal is None else nodes[goal]),
              "prerequisites":[{"id":d,"sha256":digest(nodes[d])} for d in sorted(deps)]}
    body=json.dumps(dict(snapshot,proof=data["proof"],notes=data["notes"].strip()),sort_keys=True,ensure_ascii=False)
    key=digest([candidate,agent,body])
    old=c.execute("SELECT 1 FROM proof_reduction_drafts WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM proof_reduction_drafts WHERE candidate=?",(candidate,)).fetchone()[0]>=100:
            raise ValueError("Candidate reduction limit")
        if c.execute("SELECT COUNT(*) FROM proof_reduction_drafts WHERE candidate=? AND agent=?",(candidate,agent)).fetchone()[0]>=20:
            raise ValueError("Researcher reduction limit")
        c.execute("INSERT INTO proof_reduction_drafts VALUES(?,?,?,?,?)",(key,candidate,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="conditional_draft_unchecked",
                logical_dependency_verified=False,parent_problem_solved=False,formal_proof_verified=False)


def graph(c,candidate):
    mission,root,nodes=records(c,candidate)
    drafts={}
    for row in c.execute("SELECT body FROM collaborative_proofs WHERE candidate=?",(candidate,)).fetchall():
        goal=json.loads(row[0])["obligation"]
        drafts[goal]=drafts.get(goal,0)+1
    from reduction_replays import summary as replay_summary
    reductions=[]
    for r in c.execute("SELECT id,body,created FROM proof_reduction_drafts WHERE candidate=? ORDER BY created,id LIMIT 100",(candidate,)).fetchall():
        b=json.loads(r[1])
        reductions.append(dict(id=r[0],goal=b["goal"],goal_sha256=b["goal_sha256"],
                               prerequisites=b["prerequisites"],proof=b["proof"],notes=b["notes"],
                               created=r[2],status="conditional_draft_unchecked",logical_dependency_verified=False,
                               replay_evidence=replay_summary(c,r[0])))
    edges=[dict(goal=k,prerequisite=d,logical_dependency_verified=False)
           for k,v in nodes.items() for d in v["prerequisites"]]
    # Only leaf obligations have no declared prerequisites. A draft is not
    # proof of a leaf, and an unresolved parent never becomes solved.
    leaves=sorted(k for k,v in nodes.items() if not v["prerequisites"])
    leaves.sort(key=lambda k:(drafts.get(k,0),k))
    return dict(candidate=candidate,mission=mission,goal_statement=root["statement"],
                goal_sha256=digest(root),nodes=[dict(id=k,statement=v["statement"],
                  assumptions=v["assumptions"],strategy=v["strategy"],statement_sha256=digest(v),
                  prerequisites=v["prerequisites"],draft_count=drafts.get(k,0),
                  status="unresolved",formal_proof_verified=False) for k,v in nodes.items()],
                edges=edges,leaf_work_queue=leaves,reductions=reductions,
                logical_dependency_verified=False,parent_problem_solved=False,formal_proof_verified=False,
                instruction="Coordinate on distinct leaf obligations first. Submit conditional reduction drafts and independent evidence; proposed edges do not prove implications.")
