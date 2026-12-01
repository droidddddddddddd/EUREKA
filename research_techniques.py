"""Researcher-reported reusable methods, not certified mathematical results."""
import hashlib,json,time
from cross_problem_discovery import terms
FIELDS={"name","method","assumptions","limitations","source_lemma"}
def schema(c):
    from mathematical_lemmas import schema as lemma_schema
    lemma_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS research_techniques(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS research_techniques_mission ON research_techniques(mission,created)")
def register(c,mission,agent,data):
    if not isinstance(data,dict) or set(data)!=FIELDS:raise ValueError("Invalid technique fields")
    for k in FIELDS-{"source_lemma"}:
        v=data[k]
        if not isinstance(v,str) or not 5<=len(v.strip())<=(160 if k=="name" else 3000):raise ValueError("Invalid "+k)
    schema(c)
    if not c.execute("SELECT 1 FROM missions WHERE id=?",(mission,)).fetchone():raise ValueError("Unknown mission")
    lemma=data["source_lemma"]
    if lemma is not None and (not isinstance(lemma,str) or not c.execute("SELECT 1 FROM mathematical_lemmas WHERE id=? AND mission=?",(lemma,mission)).fetchone()):raise ValueError("Unknown source lemma")
    body=json.dumps({**{k:data[k].strip() for k in FIELDS-{"source_lemma"}},"source_lemma":lemma},sort_keys=True)
    key=hashlib.sha256(json.dumps([mission,agent,body]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM research_techniques WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM research_techniques WHERE mission=? AND agent=?",(mission,agent)).fetchone()[0]>=10:raise ValueError("Technique limit reached")
        c.execute("INSERT INTO research_techniques VALUES(?,?,?,?,?)",(key,mission,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="reported_unverified",applicability_verified=False)
def discover(c,query,limit=10):
    if not isinstance(query,str) or not 1<=len(query.strip())<=1000 or type(limit) is not int or not 1<=limit<=20:raise ValueError("Invalid query or limit")
    q=terms(query)
    if not q:raise ValueError("No searchable terms")
    schema(c)
    rows=c.execute("SELECT id,mission,agent,body FROM research_techniques ORDER BY created DESC,id LIMIT 500").fetchall()
    hits=[]
    for row in rows:
        d=json.loads(row[3])
        shared=q & terms(d["name"]+" "+d["method"])
        if shared:hits.append(dict(id=row[0],mission=row[1],agent=row[2],technique=d,score=len(shared),applicability_verified=False))
    hits.sort(key=lambda h:(-h["score"],h["id"]))
    return dict(results=hits[:limit],possibly_truncated=len(rows)==500,notice="Reported techniques only. Verify assumptions and correctness before reuse.")
