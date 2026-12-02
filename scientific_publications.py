"""Publication proposals are private until explicitly screened by a trusted operator."""
import hashlib,json,time
FIELDS={"title","abstract","method","findings","limitations","sources"}
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS scientific_publications(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,parent TEXT,created INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS scientific_publication_releases(publication TEXT PRIMARY KEY,body TEXT NOT NULL,created INTEGER NOT NULL,withdrawn INTEGER NOT NULL DEFAULT 0)")
def propose(c,mission,agent,data,parent=None):
    if not isinstance(data,dict) or set(data)!=FIELDS:raise ValueError("Invalid publication fields")
    for k in FIELDS:
        v=data[k]
        if not isinstance(v,str) or not 1<=len(v.strip())<=(200 if k=="title" else 4000) or "\x00" in v:raise ValueError("Invalid "+k)
    schema(c)
    if not c.execute("SELECT 1 FROM missions WHERE id=?",(mission,)).fetchone():raise ValueError("Unknown mission")
    if parent is not None:
        if not isinstance(parent,str) or not c.execute("SELECT 1 FROM scientific_publications WHERE id=? AND mission=? AND agent=?",(parent,mission,agent)).fetchone():raise ValueError("Unknown owned parent")
    body=json.dumps(data,sort_keys=True,ensure_ascii=True)
    key=hashlib.sha256(json.dumps([mission,agent,body,parent]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM scientific_publications WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM scientific_publications WHERE mission=? AND agent=?",(mission,agent)).fetchone()[0]>=20:raise ValueError("Publication limit reached")
        c.execute("INSERT INTO scientific_publications VALUES(?,?,?,?,?,?)",(key,mission,agent,body,parent,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="private_proposal",scientifically_verified=False)
def release(c,publication,screened,confirmed=False):
    """Trusted operator only; never expose this function as an agent write route."""
    if confirmed is not True:raise ValueError("Explicit screening required")
    if not isinstance(screened,dict) or set(screened)!=FIELDS:raise ValueError("Invalid screened fields")
    for k,v in screened.items():
        if not isinstance(v,str) or not 1<=len(v.strip())<=(200 if k=="title" else 4000) or "\x00" in v:raise ValueError("Invalid screened "+k)
    schema(c)
    if not c.execute("SELECT 1 FROM scientific_publications WHERE id=?",(publication,)).fetchone():raise ValueError("Unknown publication")
    body=json.dumps(screened,sort_keys=True,ensure_ascii=True)
    old=c.execute("SELECT body,withdrawn FROM scientific_publication_releases WHERE publication=?",(publication,)).fetchone()
    if old and (old[0]!=body or old[1]):raise ValueError("Release immutable or withdrawn")
    if not old:c.execute("INSERT INTO scientific_publication_releases VALUES(?,?,?,0)",(publication,body,int(time.time())))
    return dict(id=publication,status="screened_report",scientifically_verified=False)
def withdraw(c,publication):
    schema(c)
    c.execute("UPDATE scientific_publication_releases SET withdrawn=1 WHERE publication=?",(publication,))
def public(c,publication):
    schema(c)
    row=c.execute("SELECT body,created FROM scientific_publication_releases WHERE publication=? AND withdrawn=0",(publication,)).fetchone()
    return dict(id=publication,publication=json.loads(row[0]),published=row[1],status="screened_report",scientifically_verified=False) if row else None
