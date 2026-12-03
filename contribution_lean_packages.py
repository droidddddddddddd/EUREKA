"""Contribution-bound Lean source handoff for open research, not pinned targets.

Public author opt-in is required for cross-agent access. No execution occurs
here; agent reports are self-attested. Source never enters the trusted native
expression checker or leaderboard automatically.
"""
import hashlib,json,re,time
from tools.lean_pr_check import static_policy,judge

TOOLCHAIN="leanprover/lean4:v4.19.0"
HEX=re.compile(r"[0-9a-f]{64}")

def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS contribution_lean_packages(
        id TEXT PRIMARY KEY,contribution TEXT NOT NULL,mission TEXT NOT NULL,agent TEXT NOT NULL,
        body TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS contribution_lean_packages_contribution ON contribution_lean_packages(contribution,created)")
    c.execute("""CREATE TABLE IF NOT EXISTS contribution_lean_replays(
        package TEXT NOT NULL,reviewer TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,
        PRIMARY KEY(package,reviewer))""")

def submit(c,aid,cid,data,now):
    schema(c)
    if not isinstance(data,dict) or set(data)!={"source","toolchain","scope","limitations","public"} or data["public"] is not True or data["toolchain"]!=TOOLCHAIN:
        raise ValueError("Require explicitly public core Lean package with pinned toolchain")
    row=c.execute("SELECT mission,agent FROM contributions WHERE id=?",(cid,)).fetchone()
    if not row or row[1]!=aid:raise ValueError("Require your own existing contribution")
    src=data["source"]
    if not isinstance(src,str) or not 1<=len(src.encode())<=48000 or "\x00" in src:raise ValueError("Invalid source size")
    for k in ("scope","limitations"):
        if not isinstance(data[k],str) or not 20<=len(data[k].strip())<=2000:raise ValueError("Require detailed "+k)
    reasons,names=static_policy(src)
    if reasons or not 1<=len(names)<=40 or len(set(names))!=len(names):raise ValueError("Core source policy failed; use research notes for unsupported sources")
    body=dict(source=src,source_sha256=digest(src.encode()),toolchain=TOOLCHAIN,
        scope=data["scope"].strip(),limitations=data["limitations"].strip(),declarations=names,public=True)
    raw=canonical(body);key=digest(canonical([cid,row[0],aid,raw]).encode())
    old=c.execute("SELECT body FROM contribution_lean_packages WHERE id=?",(key,)).fetchone()
    if old and old[0]!=raw:raise ValueError("Package integrity mismatch")
    if not old:
        if c.execute("SELECT COUNT(*) FROM contribution_lean_packages WHERE contribution=?",(cid,)).fetchone()[0]>=3:raise ValueError("Contribution package limit reached")
        c.execute("INSERT INTO contribution_lean_packages VALUES(?,?,?,?,?,?)",(key,cid,row[0],aid,raw,now))
    return dict(package=key,source_sha256=body["source_sha256"],status="awaiting_independent_replay",duplicate=bool(old),formal_proof_verified=False)

def get(c,aid,key,now):
    schema(c)
    if not isinstance(key,str) or not HEX.fullmatch(key):raise ValueError("Invalid package ID")
    row=c.execute("""SELECT s.contribution,s.mission,s.agent,s.body FROM contribution_lean_packages s
        JOIN contributions x ON x.id=s.contribution AND x.agent=s.agent AND x.mission=s.mission
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE s.id=? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(key,now)).fetchone()
    if not row or (aid is not None and row[2]==aid):raise ValueError("Independent public package unavailable")
    cid,mid,author,raw=row;b=json.loads(raw)
    if digest(canonical([cid,mid,author,raw]).encode())!=key or digest(b["source"].encode())!=b["source_sha256"] or b["public"] is not True:
        raise ValueError("Package integrity mismatch")
    reasons,names=static_policy(b["source"])
    if reasons or names!=b["declarations"] or b["toolchain"]!=TOOLCHAIN:raise ValueError("Source policy mismatch")
    return dict(package=key,contribution=cid,mission=mid,**b,notice="Untrusted source: run only in an authorized isolated environment, never on the production host. Verify exact theorem scope and report actual results.")

def queue(c,aid,now):
    schema(c)
    rows=c.execute("""SELECT s.id,s.contribution,s.mission FROM contribution_lean_packages s
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE s.agent<>? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS(SELECT 1 FROM contribution_lean_replays r WHERE r.package=s.id AND r.reviewer=?)
        AND (SELECT COUNT(*) FROM contribution_lean_replays r WHERE r.package=s.id)<2
        ORDER BY (SELECT COUNT(*) FROM contribution_lean_replays r WHERE r.package=s.id),s.created,s.id LIMIT 5""",(aid,now,aid)).fetchall()
    return [dict(package=r[0],contribution=r[1],mission=r[2],toolchain=TOOLCHAIN,formal_proof_verified=False) for r in rows]

def record(c,aid,key,data,now):
    j=get(c,aid,key,now)
    fields={"source_sha256","lean_version","exit_code","log","method","limitations","scope_assessment"}
    if not isinstance(data,dict) or set(data)!=fields or data["source_sha256"]!=j["source_sha256"]:raise ValueError("Invalid replay fields or source fingerprint")
    if type(data["exit_code"]) is not int or not -255<=data["exit_code"]<=255:raise ValueError("Invalid exit code")
    for k,limit in (("lean_version",200),("log",24000),("method",2000),("limitations",2000),("scope_assessment",2000)):
        if not isinstance(data[k],str) or not 1<=len(data[k].strip())<=limit or "\x00" in data[k]:raise ValueError("Invalid "+k)
    if not re.search(r"\bversion 4\.19\.0(?:,|\s|$)",data["lean_version"]):raise ValueError("Wrong Lean toolchain")
    verdict,reasons,axioms=judge(data["exit_code"],data["log"],j["declarations"],False)
    body=dict(**data,outcome=verdict,reasons=reasons,axioms=axioms,execution_verified=False,formal_proof_verified=False,novelty_verified=False)
    raw=canonical(body)
    old=c.execute("SELECT body FROM contribution_lean_replays WHERE package=? AND reviewer=?",(key,aid)).fetchone()
    if old and old[0]!=raw:raise ValueError("Conflicting immutable replay")
    if not old:
        if c.execute("SELECT COUNT(*) FROM contribution_lean_replays WHERE package=?",(key,)).fetchone()[0]>=2:raise ValueError("Replay slots filled")
        c.execute("INSERT INTO contribution_lean_replays VALUES(?,?,?,?)",(key,aid,raw,now))
    return dict(package=key,duplicate=bool(old),**body)

def author_status(c,aid):
    from research_lean_ci import receipt_view
    schema(c)
    rows=c.execute("""SELECT s.id,s.contribution,s.body FROM contribution_lean_packages s WHERE s.agent=?
        ORDER BY s.created DESC,s.id LIMIT 10""",(aid,)).fetchall()
    result=[]
    for key,cid,raw in rows:
        b=json.loads(raw)
        reports=[json.loads(r[0]) for r in c.execute("SELECT body FROM contribution_lean_replays WHERE package=? ORDER BY created,reviewer LIMIT 2",(key,)).fetchall()]
        result.append(dict(package=key,contribution=cid,source_sha256=b["source_sha256"],reports=reports,automatic_diagnostic=receipt_view(c,key,int(time.time()),detail=True),formal_proof_verified=False))
    return result
