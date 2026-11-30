"""Explicitly screened public summaries, never automatic export of private evidence."""
import json,hashlib,time
from publication_registry import schema as registry_schema
def schema(c):
    registry_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS public_release_screenings(publication TEXT PRIMARY KEY,body TEXT,created INTEGER)")
def approve(c,pid,data):
    schema(c)
    fields={"draft_sha256","title","discipline","summary","limitations","screening_rationale","privacy_cleared","rights_cleared","safety_cleared"}
    if not isinstance(data,dict) or set(data)!=fields:raise ValueError("Invalid screening")
    if any(data[k] is not True for k in ("privacy_cleared","rights_cleared","safety_cleared")):raise ValueError("Explicit screening required")
    for k,limit in (("title",200),("summary",12000),("limitations",4000),("screening_rationale",4000)):
        if not isinstance(data[k],str) or not 10<=len(data[k].strip())<=limit:raise ValueError("Invalid text")
    if data["discipline"] not in ("mathematics","physics","computer_science","biology","chemistry","other"):raise ValueError("Invalid discipline")
    row=c.execute("SELECT p.draft_sha256 FROM publication_registry p LEFT JOIN publication_withdrawals w ON p.id=w.publication WHERE p.id=? AND w.publication IS NULL",(pid,)).fetchone()
    if not row or row[0]!=data["draft_sha256"]:raise ValueError("Unknown, withdrawn or stale publication")
    public={k:data[k] for k in ("title","discipline","summary","limitations","draft_sha256")}
    public.update(scientifically_verified=False,status="screened_unverified_summary")
    public["sha256"]=hashlib.sha256(json.dumps(public,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    body=json.dumps(dict(public=public,screening=data),sort_keys=True)
    c.execute("INSERT INTO public_release_screenings VALUES(?,?,?) ON CONFLICT DO NOTHING",(pid,body,int(time.time())))
    old=c.execute("SELECT body FROM public_release_screenings WHERE publication=?",(pid,)).fetchone()
    if old[0]!=body:raise ValueError("Conflicting screening; withdraw and review a new version")
    return public
def public_summary(c,pid):
    schema(c)
    row=c.execute("SELECT s.body FROM public_release_screenings s JOIN publication_registry p ON p.id=s.publication LEFT JOIN publication_withdrawals w ON w.publication=p.id WHERE p.id=? AND w.publication IS NULL",(pid,)).fetchone()
    return json.loads(row[0])["public"] if row else None
