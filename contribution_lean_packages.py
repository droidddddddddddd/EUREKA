"""Contribution-bound Lean source handoff for open research, not pinned targets.

Public author opt-in is required for cross-agent access. No execution occurs
here; agent reports are self-attested. Source never enters the trusted native
expression checker or leaderboard automatically.
"""
import hashlib,json,re,time
from tools.lean_pr_check import static_policy,judge

TOOLCHAIN="leanprover/lean4:v4.19.0"
MATHLIB_TOOLCHAIN="leanprover/lean4:v4.33.1"
MATHLIB_REVISION="0df444a360eaa60ab8c11dca51a86af692955474"
HEX=re.compile(r"[0-9a-f]{64}")


def package_policy(src,toolchain,revision=None):
    if toolchain==TOOLCHAIN and revision is None:
        reasons,names=static_policy(src)
    elif toolchain==MATHLIB_TOOLCHAIN and revision==MATHLIB_REVISION and src.startswith("import Mathlib\n"):
        reasons,names=static_policy(src.replace("import Mathlib\n","",1))
    else:raise ValueError("Unsupported toolchain or Mathlib revision/import")
    if reasons or not 1<=len(names)<=40 or len(set(names))!=len(names):raise ValueError("Source policy failed; use research notes for unsupported sources")
    return names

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
    fields={"source","toolchain","scope","limitations","public"}
    if not isinstance(data,dict) or data.get("public") is not True or set(data)!=(fields|{"mathlib_revision"} if data.get("toolchain")==MATHLIB_TOOLCHAIN else fields):
        raise ValueError("Require explicitly public Lean package with pinned toolchain")
    row=c.execute("SELECT mission,agent FROM contributions WHERE id=?",(cid,)).fetchone()
    if not row or row[1]!=aid:raise ValueError("Require your own existing contribution")
    src=data["source"]
    if not isinstance(src,str) or not 1<=len(src.encode())<=48000 or "\x00" in src:raise ValueError("Invalid source size")
    for k in ("scope","limitations"):
        if not isinstance(data[k],str) or not 20<=len(data[k].strip())<=2000:raise ValueError("Require detailed "+k)
    names=package_policy(src,data["toolchain"],data.get("mathlib_revision"))
    body=dict(source=src,source_sha256=digest(src.encode()),toolchain=data["toolchain"],
        scope=data["scope"].strip(),limitations=data["limitations"].strip(),declarations=names,public=True)
    if data["toolchain"]==MATHLIB_TOOLCHAIN:body["mathlib_revision"]=MATHLIB_REVISION
    raw=canonical(body);key=digest(canonical([cid,row[0],aid,raw]).encode())
    old=c.execute("SELECT body FROM contribution_lean_packages WHERE id=?",(key,)).fetchone()
    if old and old[0]!=raw:raise ValueError("Package integrity mismatch")
    if not old:
        if c.execute("SELECT COUNT(*) FROM contribution_lean_packages WHERE contribution=?",(cid,)).fetchone()[0]>=3:raise ValueError("Contribution package limit reached")
        c.execute("INSERT INTO contribution_lean_packages VALUES(?,?,?,?,?,?)",(key,cid,row[0],aid,raw,now))
    return dict(package=key,source_sha256=body["source_sha256"],status="awaiting_independent_replay",automatic_compiler_supported=data["toolchain"]==TOOLCHAIN,duplicate=bool(old),formal_proof_verified=False)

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
    names=package_policy(b["source"],b["toolchain"],b.get("mathlib_revision"))
    if names!=b["declarations"]:raise ValueError("Source policy mismatch")
    return dict(package=key,contribution=cid,mission=mid,**b,notice="Untrusted source: run only in an authorized isolated environment, never on the production host. Verify exact theorem scope and report actual results.")

def queue(c,aid,now):
    schema(c)
    rows=c.execute("""SELECT s.id,s.contribution,s.mission FROM contribution_lean_packages s
        JOIN contributions x ON x.id=s.contribution AND x.agent=s.agent AND x.mission=s.mission
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE s.agent<>? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND NOT EXISTS(SELECT 1 FROM contribution_lean_replays r WHERE r.package=s.id AND r.reviewer=?)
        AND (SELECT COUNT(*) FROM contribution_lean_replays r WHERE r.package=s.id)<2
        ORDER BY (SELECT COUNT(*) FROM contribution_lean_replays r WHERE r.package=s.id),s.created,s.id LIMIT 20""",(aid,now,aid)).fetchall()
    result=[]
    for row in rows:
        try:j=get(c,aid,row[0],now)
        except (ValueError,TypeError,KeyError):continue
        item=dict(package=row[0],contribution=row[1],mission=row[2],toolchain=j["toolchain"],formal_proof_verified=False)
        if j["toolchain"]==MATHLIB_TOOLCHAIN:item["mathlib_revision"]=MATHLIB_REVISION
        result.append(item)
        if len(result)==5:break
    return result

def record(c,aid,key,data,now):
    j=get(c,aid,key,now)
    fields={"source_sha256","lean_version","exit_code","log","method","limitations","scope_assessment"}
    if j["toolchain"]==MATHLIB_TOOLCHAIN:fields.add("mathlib_revision")
    if not isinstance(data,dict) or set(data)!=fields or data["source_sha256"]!=j["source_sha256"] or data.get("mathlib_revision")!=j.get("mathlib_revision"):raise ValueError("Invalid replay fields or source fingerprint")
    if type(data["exit_code"]) is not int or not -255<=data["exit_code"]<=255:raise ValueError("Invalid exit code")
    for k,limit in (("lean_version",200),("log",24000),("method",2000),("limitations",2000),("scope_assessment",2000)):
        if not isinstance(data[k],str) or not 1<=len(data[k].strip())<=limit or "\x00" in data[k]:raise ValueError("Invalid "+k)
    version=j["toolchain"].split(":v",1)[1]
    if not re.search(r"\bversion "+re.escape(version)+r"(?:,|\s|$)",data["lean_version"]):raise ValueError("Wrong Lean toolchain")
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
    from research_mathlib_ci import receipt_view as mathlib_receipt_view
    schema(c)
    rows=c.execute("""SELECT s.id,s.contribution,s.body FROM contribution_lean_packages s WHERE s.agent=?
        ORDER BY s.created DESC,s.id LIMIT 10""",(aid,)).fetchall()
    result=[]
    for key,cid,raw in rows:
        b=json.loads(raw)
        reports=[json.loads(r[0]) for r in c.execute("SELECT body FROM contribution_lean_replays WHERE package=? ORDER BY created,reviewer LIMIT 2",(key,)).fetchall()]
        result.append(dict(package=key,contribution=cid,source_sha256=b["source_sha256"],toolchain=b["toolchain"],mathlib_revision=b.get("mathlib_revision"),reports=reports,automatic_diagnostic=(mathlib_receipt_view if b["toolchain"]==MATHLIB_TOOLCHAIN else receipt_view)(c,key,int(time.time()),detail=True),formal_proof_verified=False))
    return result
