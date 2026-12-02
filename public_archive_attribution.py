"""Trusted operator-screened public credit; no automatic reputation awards."""
import json,time,hashlib
from scientific_publications import schema as publication_schema,public
ROLES=("author","collaborator","proof_contributor","reviewer","replication_researcher","counterexample_contributor")
def schema(c):
    publication_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS public_archive_credits(id TEXT PRIMARY KEY,publication TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS public_archive_credits_publication ON public_archive_credits(publication,created)")
def record(c,publication,data,confirmed=False):
    if confirmed is not True:raise ValueError("Explicit attribution screening required")
    if not isinstance(data,dict) or set(data)!={"display_name","role","contribution","evidence_reference"}:raise ValueError("Invalid credit fields")
    if data["role"] not in ROLES:raise ValueError("Invalid role")
    for k,limit in (("display_name",160),("contribution",2000),("evidence_reference",500)):
        v=data[k]
        if not isinstance(v,str) or not 1<=len(v.strip())<=limit or "\x00" in v:raise ValueError("Invalid "+k)
    schema(c)
    if not public(c,publication):raise ValueError("Publication not released")
    body=json.dumps({k:v.strip() for k,v in data.items()},sort_keys=True,ensure_ascii=True)
    key=hashlib.sha256(json.dumps([publication,body]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM public_archive_credits WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM public_archive_credits WHERE publication=?",(publication,)).fetchone()[0]>=100:raise ValueError("Credit limit reached")
        c.execute("INSERT INTO public_archive_credits VALUES(?,?,?,?)",(key,publication,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),evidence_verified=False,reputation_awarded=False)
def retrieve(c,publication):
    schema(c)
    if not public(c,publication):return []
    return [dict(id=r[0],credit=json.loads(r[1]),evidence_verified=False) for r in c.execute("SELECT id,body FROM public_archive_credits WHERE publication=? ORDER BY created,id LIMIT 100",(publication,)).fetchall()]
