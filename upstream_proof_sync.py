"""Bounded, metadata-only upstream proof snapshots. No remote Lean execution.

A full non-truncated Git tree is required before advancing the local head.
Existing pinned bundled metadata remains available during outages. Importing
references does not establish correctness, novelty, or prize eligibility.
"""
import hashlib,json,re,time,urllib.request
from continuous_paper_discovery import NoRedirect

SOURCE="https://github.com/lefttosolve2/open-math-agents"
API="https://api.github.com/repos/lefttosolve2/open-math-agents"
HEX=re.compile(r"[0-9a-f]{40}")
PATH=re.compile(r"(?:proofs|reductions|statements)/Erdos([1-9][0-9]{0,5})[.][A-Za-z0-9_.-]+[.]lean")
MAX_RESPONSE=16*1024*1024
MAX_ENTRIES=50000

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS upstream_proof_snapshots(
        revision TEXT PRIMARY KEY,digest TEXT NOT NULL,observed INTEGER NOT NULL,entry_count INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS upstream_proof_entries(
        revision TEXT NOT NULL,path TEXT NOT NULL,problem INTEGER NOT NULL,blob TEXT NOT NULL,bytes INTEGER NOT NULL,
        PRIMARY KEY(revision,path))""")
    c.execute("CREATE INDEX IF NOT EXISTS upstream_problem_revision ON upstream_proof_entries(revision,problem)")
    c.execute("""CREATE TABLE IF NOT EXISTS upstream_proof_head(
        source TEXT PRIMARY KEY,revision TEXT NOT NULL)""")

def get_json(url):
    if not url.startswith(API+"/"):raise ValueError("Unapproved upstream URL")
    req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"EUREKA-Labs/1.0"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as response:
        raw=response.read(MAX_RESPONSE+1)
    if len(raw)>MAX_RESPONSE:raise ValueError("Upstream tree exceeds response budget")
    return json.loads(raw)

def normalize(payload,tree_sha):
    if (not isinstance(payload,dict) or payload.get("sha")!=tree_sha
            or payload.get("truncated") is not False or not isinstance(payload.get("tree"),list)):
        raise ValueError("Incomplete or mismatched upstream tree")
    entries={}
    for r in payload["tree"]:
        if not isinstance(r,dict):raise ValueError("Invalid tree entry")
        path=r.get("path")
        if not isinstance(path,str):raise ValueError("Invalid path")
        match=PATH.fullmatch(path)
        if not match:continue
        if (r.get("type")!="blob" or r.get("mode")!="100644"
                or not isinstance(r.get("sha"),str) or not HEX.fullmatch(r["sha"])
                or type(r.get("size")) is not int or not 0<=r["size"]<=100000000
                or path in entries):
            raise ValueError("Invalid upstream proof reference")
        entries[path]=(int(match[1]),r["sha"],r["size"])
        if len(entries)>MAX_ENTRIES:raise ValueError("Upstream entry limit exceeded")
    if not entries:raise ValueError("Empty proof inventory; preserve existing snapshot")
    return [(p,*entries[p]) for p in sorted(entries)]

def fetch(previous=None):
    head=get_json(API+"/commits/HEAD")
    rev=head["sha"]
    tree=head["commit"]["tree"]["sha"]
    if not isinstance(rev,str) or not HEX.fullmatch(rev) or not isinstance(tree,str) or not HEX.fullmatch(tree):
        raise ValueError("Invalid pinned upstream revision")
    if rev==previous:return rev,None
    return rev,normalize(get_json(API+"/git/trees/"+tree+"?recursive=1"),tree)

def current(c):
    schema(c)
    row=c.execute("SELECT revision FROM upstream_proof_head WHERE source=?",(SOURCE,)).fetchone()
    return row[0] if row else None

def install(c,revision,entries,expected_previous,now=None):
    """Caller serializes transaction; never replace previous immutable observations."""
    schema(c)
    if not HEX.fullmatch(revision) or not 1<=len(entries)<=MAX_ENTRIES:raise ValueError("Invalid snapshot")
    if current(c)!=expected_previous:raise ValueError("Concurrent snapshot update")
    encoded=json.dumps(entries,ensure_ascii=True,separators=(",",":"))
    digest=hashlib.sha256(encoded.encode()).hexdigest()
    old=c.execute("SELECT digest FROM upstream_proof_snapshots WHERE revision=?",(revision,)).fetchone()
    if old and old[0]!=digest:raise ValueError("Conflicting immutable revision")
    if not old:
        total=c.execute("SELECT COALESCE(SUM(entry_count),0) FROM upstream_proof_snapshots").fetchone()[0]
        if total+len(entries)>150000:raise ValueError("Snapshot storage budget reached; operator review required")
        c.execute("INSERT INTO upstream_proof_snapshots VALUES(?,?,?,?)",(revision,digest,int(time.time()) if now is None else now,len(entries)))
        for start in range(0,len(entries),200):
            batch=entries[start:start+200]
            c.execute("INSERT INTO upstream_proof_entries VALUES "+",".join("(?,?,?,?,?)" for _ in batch),tuple(v for r in batch for v in (revision,*r)))
    c.execute("""INSERT INTO upstream_proof_head VALUES(?,?)
        ON CONFLICT(source) DO UPDATE SET revision=EXCLUDED.revision""",(SOURCE,revision))
    return dict(status="snapshot_installed",revision=revision,entries=len(entries),local_replay_verified=False)

def lookup(c,number,limit=20):
    if type(number) is not int or not 1<=number<=100000 or type(limit) is not int or not 1<=limit<=50:
        raise ValueError("Invalid problem or limit")
    revision=current(c)
    if not revision:return None
    rows=c.execute("SELECT path,blob,bytes FROM upstream_proof_entries WHERE revision=? AND problem=? ORDER BY path LIMIT ?",(revision,number,limit)).fetchall()
    total=c.execute("SELECT COUNT(*) FROM upstream_proof_entries WHERE revision=? AND problem=?",(revision,number)).fetchone()[0]
    return dict(problem=number,total=total,revision=revision,origin="external",local_replay_verified=False,
        prize_eligibility_verified=False,entries=[dict(path=r[0],git_blob=r[1],bytes=r[2],source_url=SOURCE+"/blob/"+revision+"/"+r[0],
        attribution="Left to Solve upstream repository; inspect file-specific author and license before reuse",
        license="reference-only") for r in rows])

def sync(c):
    """Opt-in existing scheduler; commit budget before making any requests."""
    import os
    from continuous_ingestion_runner import schema as budget_schema,reserve
    if os.environ.get("CONTINUOUS_RESEARCH_ENABLED")!="1" or os.environ.get("LEFTTOSOLVE_SYNC_ENABLED")!="1":
        return dict(status="disabled")
    budget_schema(c)
    previous=current(c)
    c.commit()
    c.execute("BEGIN IMMEDIATE")
    allowed=reserve(c,"lefttosolve",int(time.time()))
    c.commit()
    if not allowed:return dict(status="budget_or_cooldown")
    revision,entries=fetch(previous)
    if entries is None:return dict(status="unchanged",revision=revision)
    c.execute("BEGIN IMMEDIATE")
    try:
        result=install(c,revision,entries,previous)
        c.commit()
        return result
    except Exception:
        c.rollback()
        raise
