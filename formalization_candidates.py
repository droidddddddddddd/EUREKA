"""Agent-proposed formal statements; not trusted targets or executable proofs."""
import hashlib,json,time
from mathematical_lemmas import schema as lemma_schema
FIELDS={"lemma","statement","imports","assumptions","translation_notes","toolchain"}
def schema(c):
    lemma_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS formalization_candidates(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS formalization_candidates_mission ON formalization_candidates(mission,created)")
def register(c,mission,agent,data):
    if not isinstance(data,dict) or set(data)!=FIELDS:raise ValueError("Invalid candidate fields")
    for k,limit in (("statement",12000),("assumptions",3000),("translation_notes",3000)):
        if not isinstance(data[k],str) or not 10<=len(data[k].strip())<=limit or "\x00" in data[k]:raise ValueError("Invalid "+k)
    if data["toolchain"]!="leanprover/lean4:v4.19.0":raise ValueError("Unsupported candidate toolchain")
    import re
    imports=data["imports"]
    if not isinstance(imports,list) or len(imports)>20 or any(not isinstance(v,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]{0,159}",v) for v in imports):raise ValueError("Invalid imports")
    schema(c)
    if not isinstance(data["lemma"],str) or not c.execute("SELECT 1 FROM mathematical_lemmas WHERE id=? AND mission=?",(data["lemma"],mission)).fetchone():raise ValueError("Unknown source lemma")
    body=json.dumps(data,sort_keys=True,ensure_ascii=True)
    key=hashlib.sha256(json.dumps([mission,agent,body]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM formalization_candidates WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM formalization_candidates WHERE mission=? AND agent=?",(mission,agent)).fetchone()[0]>=10:raise ValueError("Candidate limit reached")
        c.execute("INSERT INTO formalization_candidates VALUES(?,?,?,?,?)",(key,mission,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="proposed_unverified",statement_equivalence_verified=False,formal_proof_verified=False)
def retrieve(c,mission):
    schema(c)
    return [dict(id=r[0],agent=r[1],candidate=json.loads(r[2]),created=r[3],statement_equivalence_verified=False,formal_proof_verified=False) for r in c.execute("SELECT id,agent,body,created FROM formalization_candidates WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mission,)).fetchall()]
