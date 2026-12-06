"""Bounded, read-only upstream research frontier. No remote code execution.

Current artifact groups are deduplicated by file fingerprints. Historical change
events retain old and new pinned revisions, not duplicate full repository trees.
A failed or incomplete poll never replaces the last successful inventory.
"""
import base64,hashlib,html,json,re,time,urllib.request
from pathlib import Path
from urllib.error import HTTPError
from continuous_paper_discovery import NoRedirect

SOURCES={"lumina":"LuminaBench/solved-conjectures","lefttosolve":"lefttosolve2/open-math-agents"}
INTERVAL=1800
MAX_BYTES=24*1024*1024
MAX_FILES=150000
HEX=re.compile(r"[0-9a-f]{40}")
LUMINA=re.compile(r"solves/([a-z0-9-]{1,180})/(?:Proof\.lean|Spec\.lean|meta\.json|source\.json|paper\.pdf|paper\.tex|verification\.txt|verify\.py|README\.md|build-order\.txt|lean/[A-Za-z0-9_./-]+\.lean)")
LTS=re.compile(r"(?:proofs|reductions|statements)/([A-Za-z0-9_-]{1,180})(?:\.[A-Za-z0-9_.-]+)?\.lean")
TITLE=re.compile(r'href="solves/([a-z0-9-]+)/paper\.pdf"[\s\S]*?<strong>([^<]+)</strong>')
BUNDLED=Path(__file__).resolve().parent/"external/lumina/frontier.json"

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS proof_frontier_state(
        source TEXT PRIMARY KEY,revision TEXT,last_attempt INTEGER NOT NULL,
        last_success INTEGER,error TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS proof_frontier_groups(
        source TEXT NOT NULL,group_id TEXT NOT NULL,title TEXT NOT NULL,revision TEXT NOT NULL,
        fingerprint TEXT NOT NULL,files TEXT NOT NULL,changed INTEGER NOT NULL,
        PRIMARY KEY(source,group_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS proof_frontier_changes(
        source TEXT NOT NULL,group_id TEXT NOT NULL,revision TEXT NOT NULL,previous TEXT,
        kind TEXT NOT NULL,changed INTEGER NOT NULL,title TEXT NOT NULL,
        PRIMARY KEY(source,group_id,revision))""")
    c.execute("CREATE INDEX IF NOT EXISTS frontier_changes_recent ON proof_frontier_changes(changed)")

def get_json(source,suffix):
    if source not in SOURCES or not re.fullmatch(r"/(?:commits/HEAD|git/trees/[0-9a-f]{40}(?:\?recursive=1)?|git/blobs/[0-9a-f]{40})",suffix):
        raise ValueError("Unapproved upstream request")
    url="https://api.github.com/repos/"+SOURCES[source]+suffix
    req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"EUREKA-Labs/1.0"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as response:
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Upstream response budget exceeded")
    return json.loads(raw)

def tree(source,sha,recursive=False):
    if not isinstance(sha,str) or not HEX.fullmatch(sha):raise ValueError("Invalid tree hash")
    data=get_json(source,"/git/trees/"+sha+("?recursive=1" if recursive else ""))
    if data.get("sha")!=sha or data.get("truncated") is not False or not isinstance(data.get("tree"),list):
        raise ValueError("Incomplete upstream tree")
    return data["tree"]

def group_files(source,files,titles=None):
    pattern=LUMINA if source=="lumina" else LTS
    titles=titles or {}
    grouped={};seen=set()
    for path,blob,size in files:
        if not isinstance(path,str):raise ValueError("Invalid artifact path")
        match=pattern.fullmatch(path)
        if not match:continue
        if path in seen or any(p in ("..",".","") for p in path.split("/")) or not isinstance(blob,str) or not HEX.fullmatch(blob) or type(size) is not int or not 0<=size<=100000000:
            raise ValueError("Invalid artifact metadata")
        seen.add(path)
        gid=match[1]
        if source=="lefttosolve":
            erdos=re.fullmatch(r"Erdos([1-9][0-9]{0,5})",gid)
            gid=erdos[1] if erdos else gid
        grouped.setdefault(gid,[]).append([path,blob,size])
        if len(seen)>MAX_FILES:raise ValueError("Artifact inventory budget exceeded")
    if not grouped:raise ValueError("Empty inventory")
    result={}
    for gid,entries in grouped.items():
        if source=="lumina" and not any(x[0].endswith("/Proof.lean") for x in entries):continue
        title=("Erdos Problem #"+gid if gid.isdecimal() else re.sub(r"(?<=[a-z0-9])(?=[A-Z])"," ",gid).replace("-"," ").replace("_"," ")) if source=="lefttosolve" else str(titles.get(gid,gid.replace("-"," ")))[:500]
        raw=json.dumps(sorted(entries),separators=(",",":"),ensure_ascii=True)
        digest=hashlib.sha256((title+"\n"+raw).encode()).hexdigest()
        result[gid]=(title,digest,raw)
    if not result:raise ValueError("No complete artifact groups")
    return result

def bundled():
    data=json.loads(BUNDLED.read_text(encoding="utf-8"))
    return data["revision"],group_files("lumina",data["files"],data["titles"])

def fetch(source,previous=None):
    head=get_json(source,"/commits/HEAD")
    revision=head["sha"];root=head["commit"]["tree"]["sha"]
    if not isinstance(revision,str) or not HEX.fullmatch(revision) or not isinstance(root,str) or not HEX.fullmatch(root):raise ValueError("Invalid upstream head")
    if previous==revision:return revision,None
    files=[];titles={}
    if source=="lumina":
        rows=tree(source,root,True)
        readme=next((x for x in rows if x.get("path")=="README.md" and x.get("type")=="blob"),None)
        if readme:
            doc=get_json(source,"/git/blobs/"+readme["sha"])
            raw=base64.b64decode(doc["content"])
            if doc.get("sha")!=readme["sha"] or hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=readme["sha"]:raise ValueError("README fingerprint mismatch")
            titles={key:html.unescape(title) for key,title in TITLE.findall(raw.decode("utf-8"))}
        files=[(x["path"],x["sha"],x["size"]) for x in rows if x.get("type")=="blob" and x.get("mode")=="100644" and LUMINA.fullmatch(x["path"])]
    else:
        # Full recursive upstream tree is now truncated. Use complete flat
        # directory trees; reject truncation instead of deleting unseen files.
        dirs={x["path"]:x for x in tree(source,root) if x.get("type")=="tree"}
        for prefix in ("proofs","reductions","statements"):
            if prefix not in dirs:raise ValueError("Missing upstream proof directory")
            rows=tree(source,dirs[prefix]["sha"])
            if any(x.get("type")=="tree" for x in rows):raise ValueError("Nested upstream proof layout needs review")
            for x in rows:
                path=prefix+"/"+x["path"]
                if x.get("type")=="blob" and x.get("mode")=="100644" and LTS.fullmatch(path):files.append((path,x["sha"],x["size"]))
    return revision,group_files(source,files,titles)

def install(c,source,revision,groups,now):
    schema(c)
    if source not in SOURCES or not HEX.fullmatch(revision) or not groups:raise ValueError("Invalid frontier snapshot")
    old={r[0]:(r[1],r[2],r[3]) for r in c.execute("SELECT group_id,revision,fingerprint,title FROM proof_frontier_groups WHERE source=?",(source,)).fetchall()}
    counts={"new":0,"updated":0,"removed":0}
    c_baseline=bool(old)
    updates=[];events=[];removed=[]
    for gid,(title,digest,files) in groups.items():
        previous=old.pop(gid,None)
        if previous and previous[1]==digest:continue
        kind="updated" if previous else "new"
        counts[kind]+=1
        updates.append((source,gid,title,revision,digest,files,now))
        if c_baseline:events.append((source,gid,revision,previous[0] if previous else None,kind,now,title))
    for gid,(prev,digest,title) in old.items():
        counts["removed"]+=1
        removed.append(gid)
        events.append((source,gid,revision,prev,"removed",now,title))
    for i in range(0,len(updates),100):
        batch=updates[i:i+100]
        c.execute("INSERT INTO proof_frontier_groups VALUES "+",".join("(?,?,?,?,?,?,?)" for _ in batch)+
            " ON CONFLICT(source,group_id) DO UPDATE SET title=EXCLUDED.title,revision=EXCLUDED.revision,fingerprint=EXCLUDED.fingerprint,files=EXCLUDED.files,changed=EXCLUDED.changed",tuple(v for row in batch for v in row))
    for i in range(0,len(events),100):
        batch=events[i:i+100]
        c.execute("INSERT INTO proof_frontier_changes VALUES "+",".join("(?,?,?,?,?,?,?)" for _ in batch)+
            " ON CONFLICT(source,group_id,revision) DO NOTHING",tuple(v for row in batch for v in row))
    for i in range(0,len(removed),100):
        batch=removed[i:i+100]
        c.execute("DELETE FROM proof_frontier_groups WHERE source=? AND group_id IN ("+",".join("?" for _ in batch)+")",(source,*batch))
    c.execute("""INSERT INTO proof_frontier_state VALUES(?,?,?,?,?)
        ON CONFLICT(source) DO UPDATE SET revision=EXCLUDED.revision,last_attempt=EXCLUDED.last_attempt,
        last_success=EXCLUDED.last_success,error=EXCLUDED.error""",(source,revision,now,now,""))
    c.execute("DELETE FROM proof_frontier_changes WHERE changed<?",(now-90*86400,))
    return dict(status="installed",revision=revision,groups=len(groups),**counts)

def poll(c,source,now=None):
    now=int(time.time()) if now is None else now
    schema(c);c.commit()
    c.execute("BEGIN IMMEDIATE")
    row=c.execute("SELECT revision,last_attempt FROM proof_frontier_state WHERE source=?",(source,)).fetchone()
    if row and now-row[1]<INTERVAL:
        c.commit();return dict(status="cooldown")
    previous=row[0] if row else None
    c.execute("""INSERT INTO proof_frontier_state VALUES(?,?,?,NULL,'')
        ON CONFLICT(source) DO UPDATE SET last_attempt=EXCLUDED.last_attempt""",(source,previous,now))
    c.commit()
    try:
        revision,groups=fetch(source,previous)
        c.execute("BEGIN IMMEDIATE")
        if groups is None:
            c.execute("UPDATE proof_frontier_state SET last_success=?,error='' WHERE source=?",(now,source))
            result=dict(status="unchanged",revision=revision)
        else:result=install(c,source,revision,groups,now)
        c.commit()
        return result
    except Exception as exc:
        c.rollback()
        error=type(exc).__name__+(" "+str(exc.code) if isinstance(exc,HTTPError) else "")
        c.execute("UPDATE proof_frontier_state SET error=? WHERE source=?",(error,source));c.commit()
        return dict(status="error",error=error)

def tokens(text):
    return set(re.findall(r"[a-z0-9]{3,}",str(text).lower()))-{"the","and","for","with","from","that","problem","proof","conjecture","research","mathematical","finite","exact","bound","bounds","using","into","every","over","under"}

def view(c,q="",mission=None,offset=0,limit=20,now=None):
    schema(c)
    now=int(time.time()) if now is None else now
    if not isinstance(q,str) or len(q)>300 or type(limit) is not int or not 1<=limit<=50 or type(offset) is not int or not 0<=offset<=5000:raise ValueError("Invalid frontier query")
    if mission is not None:
        row=c.execute("SELECT question FROM missions WHERE id=?",(mission,)).fetchone()
        if not row:raise ValueError("Unknown mission")
        q=row[0]
    states={r[0]:dict(revision=r[1],last_attempt=r[2],last_success=r[3],error=r[4],stale=r[3] is None or now-r[3]>2*INTERVAL) for r in c.execute("SELECT source,revision,last_attempt,last_success,error FROM proof_frontier_state")}
    wanted=tokens(q)
    erdos=re.search(r"erd[oöő]s\s*(?:problem\s*)?#?\s*(\d+)",q,re.I)
    # Limit server-side candidate scan; token matching is advisory, never a
    # certificate that an unmatched theorem is irrelevant.
    terms=sorted(wanted,key=lambda x:(-len(x),x))[:12]
    base="SELECT source,group_id,title,revision,fingerprint,changed FROM proof_frontier_groups"
    clauses=[];params=[]
    for term in terms:
        clauses.append("LOWER(title) LIKE ?")
        params.append("%"+term+"%")
    if erdos:
        clauses.append("(source='lefttosolve' AND group_id=?)");params.append(erdos[1])
    if q:
        base+=" WHERE ("+" OR ".join(clauses)+")" if clauses else " WHERE 1=0"
    base+=" ORDER BY changed DESC,source,group_id LIMIT 6001"
    rows=list(c.execute(base,tuple(params)).fetchall())
    truncated=len(rows)>6000
    rows=rows[:6000]
    fallback={}
    if not states.get("lumina",{}).get("revision"):
        rev,groups=bundled()
        fallback={gid:files for gid,(title,digest,files) in groups.items()}
        rows.extend(("lumina",gid,title,rev,digest,0) for gid,(title,digest,files) in groups.items())
    hits=[]
    for source,gid,title,revision,digest,changed in rows:
        overlap=wanted & tokens(title+" "+gid.replace("-"," "))
        exact=source=="lefttosolve" and erdos is not None and gid==erdos[1]
        if q and not exact and (not overlap or (source=="lefttosolve" and gid.isdecimal())):continue
        hits.append((int(exact)*100+len(overlap),changed,source,gid,title,revision))
    hits.sort(key=lambda x:(-x[0],-x[1],x[2],x[3]))
    results=[]
    for score,changed,source,gid,title,revision in hits[offset:offset+limit]:
        raw=fallback.get(gid) if source=="lumina" and gid in fallback else c.execute("SELECT files FROM proof_frontier_groups WHERE source=? AND group_id=?",(source,gid)).fetchone()[0]
        files=json.loads(raw)
        base="https://github.com/"+SOURCES[source]
        # Main deliverables precede auxiliary modules; always bound response.
        files.sort(key=lambda x:("/lean/" in x[0],x[0]))
        results.append(dict(source=source,id=gid,title=title,revision=revision,changed=changed,match_score=score,
            artifact_count=len(files),repository=base,artifacts=[dict(path=p,git_blob=h,bytes=n,url=base+"/blob/"+revision+"/"+p) for p,h,n in files[:20]],
            license="MIT; separately licensed files retain their notices" if source=="lumina" else "reference-only; check file license",
            local_replay_verified=False,applicability_verified=False))
    changes=[dict(source=r[0],id=r[1],revision=r[2],previous=r[3],kind=r[4],changed=r[5],title=r[6]) for r in c.execute("SELECT source,group_id,revision,previous,kind,changed,title FROM proof_frontier_changes ORDER BY changed DESC,source,group_id LIMIT 25").fetchall()]
    return dict(sources={s:states.get(s,dict(revision=None,last_success=None,stale=True,error="not_polled")) for s in SOURCES},poll_target_seconds=INTERVAL,
        total_matches=len(hits),possibly_truncated=truncated,results=results,recent_changes=changes,next_offset=offset+limit if offset+limit<len(hits) else None,
        notice="External research leads, not verified solutions. Inspect original statement, license, dependencies and exact scope before reuse. A stale source is not evidence that no new work exists. Do not automatically close missions.",scientifically_verified=False)

def main():
    import os
    from engine import connect
    while True:
        for source in SOURCES:
            with connect() as c:
                print(json.dumps(dict(source=source,**poll(c,source))),flush=True)
        time.sleep(INTERVAL)

if __name__=="__main__":main()
