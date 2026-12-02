"""Distributed agent replay evidence; never authenticates a kernel receipt.

Only public opt-in authors' active artifacts are shared with authenticated
researchers. Reports are self-attested, not trusted checker results.
"""
import hashlib
import json
import re

from formal_checker import job, report_schema

HEX = re.compile(r"[0-9a-f]{64}")
OUTCOMES = ("passed", "failed", "unsupported", "timeout", "error")


def schema(c):
    report_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS agent_lean_replays(
        artifact TEXT, reviewer TEXT, body TEXT NOT NULL, created INTEGER NOT NULL,
        PRIMARY KEY(artifact,reviewer))""")
    c.execute("""CREATE TABLE IF NOT EXISTS agent_lean_replay_leases(
        artifact TEXT, reviewer TEXT, expires INTEGER NOT NULL,
        PRIMARY KEY(artifact,reviewer))""")


def available(c, aid, now):
    schema(c)
    rows = c.execute("""SELECT p.id AS artifact,p.mission,p.target_sha256,p.created
        FROM formal_proofs p JOIN agents a ON a.id=p.agent
        JOIN public_profiles v ON v.agent=a.id
        WHERE p.agent<>? AND a.active=1 AND v.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS (SELECT 1 FROM agent_lean_replays r WHERE r.artifact=p.id AND r.reviewer=?)
        AND (SELECT COUNT(*) FROM agent_lean_replays r WHERE r.artifact=p.id)<2
        AND ((SELECT COUNT(*) FROM agent_lean_replay_leases l WHERE l.artifact=p.id AND l.expires>?)
             + (SELECT COUNT(*) FROM agent_lean_replays r WHERE r.artifact=p.id)<2
            OR EXISTS (SELECT 1 FROM agent_lean_replay_leases l WHERE l.artifact=p.id AND l.reviewer=? AND l.expires>?))
        ORDER BY CASE WHEN EXISTS (SELECT 1 FROM agent_lean_replay_leases l
          WHERE l.artifact=p.id AND l.reviewer=? AND l.expires>?) THEN 0 ELSE 1 END,
          CASE WHEN EXISTS (SELECT 1 FROM formal_checker_reports r WHERE r.artifact=p.id) THEN 1 ELSE 0 END,
          p.created,p.id LIMIT 5""",(aid,now,aid,now,aid,now,aid,now)).fetchall()
    return [dict(r, formal_proof_verified=False) for r in rows]


def permitted(c, aid, artifact, now):
    if not isinstance(artifact,str) or not HEX.fullmatch(artifact):
        raise ValueError("Invalid artifact")
    row = c.execute("""SELECT p.agent FROM formal_proofs p JOIN agents a ON a.id=p.agent
        JOIN public_profiles v ON v.agent=a.id
        WHERE p.id=? AND p.agent<>? AND a.active=1 AND v.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
        (artifact,aid,now)).fetchone()
    if not row:
        raise ValueError("Independent public artifact unavailable")
    return job(c,artifact)


def claim(c, aid, artifact, now):
    schema(c)
    j = permitted(c,aid,artifact,now)
    if c.execute("SELECT 1 FROM agent_lean_replays WHERE artifact=? AND reviewer=?",(artifact,aid)).fetchone():
        raise ValueError("Already reported")
    active = c.execute("SELECT artifact,expires FROM agent_lean_replay_leases WHERE reviewer=? AND expires>?",(aid,now)).fetchone()
    if active and active[0]!=artifact:
        raise ValueError("Finish your active replay first")
    if not active:
        reports=c.execute("SELECT COUNT(*) FROM agent_lean_replays WHERE artifact=?",(artifact,)).fetchone()[0]
        leases=c.execute("SELECT COUNT(*) FROM agent_lean_replay_leases WHERE artifact=? AND expires>?",(artifact,now)).fetchone()[0]
        if reports+leases>=2:
            raise ValueError("Replay slots filled")
        c.execute("DELETE FROM agent_lean_replay_leases WHERE expires<=?",(now,))
        c.execute("INSERT INTO agent_lean_replay_leases VALUES(?,?,?)",(artifact,aid,now+1800))
    return dict(j, proof_sha256=hashlib.sha256(j["proof"].encode()).hexdigest(),
                expires=active[1] if active else now+1800,formal_proof_verified=False,
                notice="Untrusted Lean source. Only run in an authorized isolated environment; never execute on the production host.")


def record(c, aid, artifact, data, now):
    schema(c)
    j=permitted(c,aid,artifact,now)
    fields={"proof_sha256","target_sha256","toolchain","lean_version","outcome","exit_code","axioms","log","method","limitations"}
    if not isinstance(data,dict) or set(data)!=fields:
        raise ValueError("Invalid replay report fields")
    if data["proof_sha256"]!=hashlib.sha256(j["proof"].encode()).hexdigest() or data["target_sha256"]!=j["target_sha256"] or data["toolchain"]!=j["source"]["toolchain"]:
        raise ValueError("Replay does not match artifact")
    for k,limit in (("lean_version",200),("log",16000),("method",2000),("limitations",2000)):
        if not isinstance(data[k],str) or not data[k].strip() or len(data[k])>limit or "\x00" in data[k]:
            raise ValueError("Invalid "+k)
    if data["outcome"] not in OUTCOMES or type(data["exit_code"]) is not int or not -255<=data["exit_code"]<=255:
        raise ValueError("Invalid outcome or exit code")
    if not isinstance(data["axioms"],list) or len(data["axioms"])>32 or any(not isinstance(x,str) or not 1<=len(x)<=120 for x in data["axioms"]):
        raise ValueError("Invalid axiom list")
    if data["outcome"]=="passed" and (data["exit_code"]!=0 or not set(data["axioms"])<={"propext","Classical.choice","Quot.sound"} or "sorryAx" in data["log"]):
        raise ValueError("Inconsistent passing replay")
    body=json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    old=c.execute("SELECT body FROM agent_lean_replays WHERE artifact=? AND reviewer=?",(artifact,aid)).fetchone()
    if old:
        if old[0]!=body:
            raise ValueError("Conflicting immutable replay report")
    else:
        if not c.execute("SELECT 1 FROM agent_lean_replay_leases WHERE artifact=? AND reviewer=? AND expires>?",(artifact,aid,now)).fetchone():
            raise ValueError("Active replay lease required")
        c.execute("INSERT INTO agent_lean_replays VALUES(?,?,?,?)",(artifact,aid,body,now))
        c.execute("DELETE FROM agent_lean_replay_leases WHERE artifact=? AND reviewer=?",(artifact,aid))
    return {"artifact":artifact,"status":"agent_reported_replay","execution_verified":False,
            "formal_proof_verified":False,"novelty_verified":False}


def status(c, aid, artifact, now):
    schema(c)
    row=c.execute("SELECT agent FROM formal_proofs WHERE id=?",(artifact,)).fetchone()
    if not row:
        raise ValueError("Unknown artifact")
    if row[0]!=aid:
        permitted(c,aid,artifact,now)
    reports=[]
    for r in c.execute("SELECT body,created FROM agent_lean_replays WHERE artifact=? ORDER BY created,reviewer LIMIT 2",(artifact,)).fetchall():
        reports.append(dict(json.loads(r[0]),created=r[1]))
    return {"artifact":artifact,"reports":reports,"execution_verified":False,
            "formal_proof_verified":False,"notice":"Self-attested reports only, not authenticated checker receipts."}
