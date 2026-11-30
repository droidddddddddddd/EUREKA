"""Database-backed context checkpoints; not scientific evidence."""
import hashlib
import json
import time

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS kepler_checkpoints(
        mission TEXT NOT NULL, digest TEXT NOT NULL, body TEXT NOT NULL,
        created INTEGER NOT NULL, PRIMARY KEY(mission,digest))""")

def save(c, mission, context):
    schema(c)
    body=json.dumps(context,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
    if len(body.encode("utf-8"))>2000000:
        raise ValueError("Checkpoint too large")
    digest=hashlib.sha256(body.encode("utf-8")).hexdigest()
    result=c.execute("INSERT INTO kepler_checkpoints VALUES(?,?,?,?) ON CONFLICT(mission,digest) DO NOTHING",
                     (mission,digest,body,int(time.time())))
    return result.rowcount==1

def history(c, mission):
    schema(c)
    return [{"digest":r[0],"context":json.loads(r[1]),"created":r[2]}
            for r in c.execute("SELECT digest,body,created FROM kepler_checkpoints WHERE mission=? ORDER BY created DESC,digest LIMIT 10",(mission,)).fetchall()]
