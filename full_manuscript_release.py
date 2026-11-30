"""Separate, explicit clearance of a complete public manuscript copy."""
import hashlib,json,time
from public_release_screening import schema as screening_schema,public_summary

def schema(c):
    screening_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS full_manuscript_releases(publication TEXT PRIMARY KEY,body TEXT,created INTEGER)")

def approve(c,pid,data):
    schema(c)
    s=public_summary(c,pid)
    fields={"summary_sha256","draft_sha256","sections","privacy_cleared","rights_cleared","safety_cleared","author_consent_attested","complete_copy_reviewed","rationale"}
    if not s or not isinstance(data,dict) or set(data)!=fields:raise ValueError("Invalid release")
    if data["summary_sha256"]!=s["sha256"] or data["draft_sha256"]!=s["draft_sha256"]:raise ValueError("Stale release")
    if any(data[k] is not True for k in ("privacy_cleared","rights_cleared","safety_cleared","author_consent_attested","complete_copy_reviewed")):raise ValueError("Explicit full-copy clearance required")
    if not isinstance(data["rationale"],str) or not 20<=len(data["rationale"].strip())<=3000:raise ValueError("Rationale required")
    sections=data["sections"]
    if not isinstance(sections,list) or not 1<=len(sections)<=30:raise ValueError("Invalid sections")
    for section in sections:
        if not isinstance(section,dict) or set(section)!={"title","content"}:raise ValueError("Invalid section")
        if any(not isinstance(section[k],str) or not 1<=len(section[k].strip())<=limit for k,limit in (("title",200),("content",12000))):raise ValueError("Invalid section text")
    if sum(len(x["content"]) for x in sections)>18000:raise ValueError("Public copy too large")
    public=dict(title=s["title"],discipline=s["discipline"],draft_sha256=s["draft_sha256"],summary_sha256=s["sha256"],sections=sections,status="screened_unverified_manuscript_copy",scientifically_verified=False,authorship_confirmed=False)
    public["sha256"]=hashlib.sha256(json.dumps(public,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    body=json.dumps(dict(public=public,clearance=data),sort_keys=True)
    c.execute("INSERT INTO full_manuscript_releases VALUES(?,?,?) ON CONFLICT DO NOTHING",(pid,body,int(time.time())))
    if c.execute("SELECT body FROM full_manuscript_releases WHERE publication=?",(pid,)).fetchone()[0]!=body:raise ValueError("Conflicting release")
    return public

def public_copy(c,pid):
    schema(c)
    if not public_summary(c,pid):return None
    row=c.execute("SELECT body FROM full_manuscript_releases WHERE publication=?",(pid,)).fetchone()
    return json.loads(row[0])["public"] if row else None
