"""Screened historical reports, not automatic verification of research events."""
import hashlib,json,time
from scientific_publications import schema as publication_schema,public
KINDS=("hypothesis","experiment","counterexample","refinement","proof_attempt","verification_attempt","publication","correction")
def schema(c):
    publication_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS public_archive_timeline(id TEXT PRIMARY KEY,publication TEXT NOT NULL,occurred INTEGER NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS public_archive_timeline_order ON public_archive_timeline(publication,occurred)")
def record(c,publication,data,confirmed=False):
    if confirmed is not True:raise ValueError("Explicit milestone screening required")
    if not isinstance(data,dict) or set(data)!={"kind","occurred","description","evidence_reference"}:raise ValueError("Invalid milestone fields")
    if data["kind"] not in KINDS:raise ValueError("Invalid milestone kind")
    if type(data["occurred"]) is not int or not 0<=data["occurred"]<=int(time.time()):raise ValueError("Invalid event time")
    for k,limit in (("description",2000),("evidence_reference",500)):
        v=data[k]
        if not isinstance(v,str) or not 1<=len(v.strip())<=limit or "\x00" in v:raise ValueError("Invalid "+k)
    schema(c)
    if not public(c,publication):raise ValueError("Publication not released")
    body=json.dumps(data,sort_keys=True,ensure_ascii=True)
    key=hashlib.sha256(json.dumps([publication,body]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM public_archive_timeline WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM public_archive_timeline WHERE publication=?",(publication,)).fetchone()[0]>=100:raise ValueError("Milestone limit reached")
        c.execute("INSERT INTO public_archive_timeline VALUES(?,?,?,?,?)",(key,publication,data["occurred"],body,int(time.time())))
    return dict(id=key,duplicate=bool(old),event_verified=False)
def retrieve(c,publication):
    schema(c)
    if not public(c,publication):return []
    return [dict(id=r[0],event=json.loads(r[1]),event_verified=False) for r in c.execute("SELECT id,body FROM public_archive_timeline WHERE publication=? ORDER BY occurred,id LIMIT 100",(publication,)).fetchall()]
