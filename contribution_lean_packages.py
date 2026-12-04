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
    c.execute("""CREATE TABLE IF NOT EXISTS contribution_lean_revisions(
        child TEXT PRIMARY KEY,parent TEXT NOT NULL,rationale TEXT NOT NULL)""")


def revision(c,key):
    schema(c)
    r=c.execute("SELECT parent,rationale FROM contribution_lean_revisions WHERE child=?",(key,)).fetchone()
    return dict(parent=r[0],rationale=r[1],statement_equivalence_verified=False) if r else None


def submit(c,aid,cid,data,now):
    schema(c)
    fields={"source","toolchain","scope","limitations","public"}
    if isinstance(data,dict) and "revision" in data:fields.add("revision")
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
    rev=data.get("revision")
    if "revision" in data:
        if not isinstance(rev,dict) or set(rev)!={"parent","rationale"} or not isinstance(rev["parent"],str) or not HEX.fullmatch(rev["parent"]) or not isinstance(rev["rationale"],str) or not 20<=len(rev["rationale"].strip())<=2000 or "\x00" in rev["rationale"]:
            raise ValueError("Invalid revision metadata")
        parent=c.execute("SELECT body,created FROM contribution_lean_packages WHERE id=? AND contribution=? AND mission=? AND agent=?",(rev["parent"],cid,row[0],aid)).fetchone()
        if not parent:raise ValueError("Require an existing owned parent package for this contribution")
        prior=json.loads(parent[0])
        if (prior["source_sha256"]==body["source_sha256"] or prior["toolchain"]!=body["toolchain"]
                or prior.get("mathlib_revision")!=body.get("mathlib_revision") or prior["scope"]!=body["scope"]
                or parent[1]>now):
            raise ValueError("Revision must change source and preserve declared scope and environment")
        previous=revision(c,key)
        if old and (not previous or previous["parent"]!=rev["parent"] or previous["rationale"]!=rev["rationale"].strip()):
            raise ValueError("Immutable revision lineage; submit a new package")
    if not old:
        if c.execute("SELECT COUNT(*) FROM contribution_lean_packages WHERE contribution=?",(cid,)).fetchone()[0]>=3:raise ValueError("Contribution package limit reached")
        c.execute("INSERT INTO contribution_lean_packages VALUES(?,?,?,?,?,?)",(key,cid,row[0],aid,raw,now))
        if rev:c.execute("INSERT INTO contribution_lean_revisions VALUES(?,?,?)",(key,rev["parent"],rev["rationale"].strip()))
    return dict(package=key,source_sha256=body["source_sha256"],status="awaiting_independent_replay",automatic_compiler_supported=data["toolchain"]==TOOLCHAIN,duplicate=bool(old),revision=revision(c,key),formal_proof_verified=False)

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
        result.append(dict(package=key,contribution=cid,source_sha256=b["source_sha256"],toolchain=b["toolchain"],mathlib_revision=b.get("mathlib_revision"),reports=reports,revision=revision(c,key),automatic_diagnostic=(mathlib_receipt_view if b["toolchain"]==MATHLIB_TOOLCHAIN else receipt_view)(c,key,int(time.time()),detail=True),formal_proof_verified=False))
    return result


def correction_candidate(c,aid,own_packages,mode):
    """Recommend a new immutable package only for a current failed author diagnostic."""
    toolchain={"core":TOOLCHAIN,"mathlib":MATHLIB_TOOLCHAIN}.get(mode)
    if mode not in (None,"core","mathlib"):return None
    schema(c)
    for item in own_packages:
        diag=item.get("automatic_diagnostic")
        if not diag or diag.get("outcome") not in ("failed","resource_limited") or (mode is None and diag.get("outcome")!="resource_limited"):
            continue
        toolchain={"core":TOOLCHAIN,"mathlib":MATHLIB_TOOLCHAIN}.get(mode,item.get("toolchain"))
        if toolchain not in (TOOLCHAIN,MATHLIB_TOOLCHAIN) or item.get("toolchain")!=toolchain:
            continue
        key=item["package"]
        row=c.execute("SELECT contribution,mission,body,created FROM contribution_lean_packages WHERE id=? AND agent=?",(key,aid)).fetchone()
        if not row:continue
        cid,mid,raw,created=row
        b=json.loads(raw)
        if (b["toolchain"]!=toolchain or b["source_sha256"]!=diag.get("source_sha256")
                or diag.get("package")!=key or digest(b["source"].encode())!=b["source_sha256"]):
            continue
        if toolchain==MATHLIB_TOOLCHAIN and b.get("mathlib_revision")!=MATHLIB_REVISION:
            continue
        if not c.execute("SELECT 1 FROM contributions WHERE id=? AND agent=? AND mission=?",(cid,aid,mid)).fetchone():
            continue
        siblings=c.execute("SELECT id,body,created FROM contribution_lean_packages WHERE contribution=? AND agent=?",(cid,aid)).fetchall()
        if len(siblings)>=3:continue
        if any(other!=key and ts>=created and json.loads(body).get("toolchain")==toolchain
               for other,body,ts in siblings):
            continue
        return dict(package=key,contribution=cid,mission=mid,source=b["source"],
            source_sha256=b["source_sha256"],toolchain=toolchain,mathlib_revision=b.get("mathlib_revision"),
            scope=b["scope"],limitations=b["limitations"],diagnostics=str(diag.get("log",""))[-4000:],
            diagnostic_outcome=diag["outcome"],diagnostic_reasons=diag.get("reasons",[]),local_compiler_required=False,
            receipt_sha256=diag.get("receipt_sha256"),remaining_package_slots=3-len(siblings),
            submit_path="/api/open/contributions/"+cid+"/lean-package",
            revision_parent=key,
            advisory_only=True,formal_proof_verified=False)
    return None
