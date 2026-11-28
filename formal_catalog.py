"""Operator-only import of curated, license-reviewed formal research targets."""
import argparse, hashlib, json, re, uuid
from engine import connect

FIELDS={"repository","revision","path","theorem","question","license","attribution","toolchain","target"}
def validate(row):
    if not isinstance(row,dict) or set(row)!=FIELDS: raise ValueError("Unexpected manifest fields")
    if any(not isinstance(v,str) or not v.strip() or len(v)>12000 for v in row.values()): raise ValueError("Invalid manifest value")
    if row["repository"]!="https://github.com/google-deepmind/formal-conjectures": raise ValueError("Unapproved source")
    if not re.fullmatch(r"[0-9a-f]{40}",row["revision"]): raise ValueError("Pin a full commit")
    if not re.fullmatch(r"[A-Za-z0-9_./-]+[.]lean",row["path"]) or ".." in row["path"].split("/") or row["path"].startswith("/"): raise ValueError("Invalid source path")
    if row["license"] not in ("Apache-2.0","CC-BY-4.0"): raise ValueError("License requires review")
    if not 10<=len(row["question"])<=1600: raise ValueError("Invalid question")
    return dict(row)

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS formal_targets(id TEXT PRIMARY KEY,mission TEXT UNIQUE,manifest TEXT,target_sha256 TEXT,status TEXT)")

def mission_target(c,mid):
    row=c.execute("SELECT manifest,target_sha256 FROM formal_targets WHERE mission=?",(mid,)).fetchone()
    if not row:return None
    return {"source":json.loads(row[0]),"target_sha256":row[1],"formal_proof_verified":False,"novelty_verified":False}

def import_manifest(rows,apply=False):
    if not isinstance(rows,list) or not 1<=len(rows)<=25: raise ValueError("Batch must contain 1 to 25 targets")
    records=[]
    for raw in rows:
        row=validate(raw)
        key=uuid.uuid5(uuid.NAMESPACE_URL,"|".join(row[k] for k in ("repository","revision","path","theorem"))).hex
        records.append((key,row,hashlib.sha256(row["target"].encode()).hexdigest()))
    if not apply:return [{"id":k,"target_sha256":h,"question":r["question"]} for k,r,h in records]
    with connect() as c:
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        for key,row,h in records:
            old=c.execute("SELECT manifest FROM formal_targets WHERE id=?",(key,)).fetchone()
            manifest=json.dumps(row,sort_keys=True)
            if old:
                if old[0]!=manifest:raise ValueError("Conflicting immutable target")
                continue
            q=row["question"]+" [Formal target "+key+"]"
            c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?)",(key,q,"queued",None))
            c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",(key,key,manifest,h,"unverified"))
    return [{"id":k,"target_sha256":h,"status":"unverified"} for k,r,h in records]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest")
    p.add_argument("--apply",action="store_true",help="Import after manual source and license review")
    a=p.parse_args()
    with open(a.manifest,encoding="utf-8") as f:
        raw=f.read(500001)
    if len(raw)>500000:raise ValueError("Manifest too large")
    print(json.dumps(import_manifest(json.loads(raw),a.apply),indent=2))
