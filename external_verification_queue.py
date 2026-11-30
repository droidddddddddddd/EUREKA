"""External integrity jobs only. Caller owns transaction; never certifies a theorem."""
import hashlib
import secrets
import time
import json
from external_proof_index import inventory

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS external_verification_jobs(
        id TEXT PRIMARY KEY, path TEXT NOT NULL, revision TEXT NOT NULL,
        blob TEXT NOT NULL, state TEXT NOT NULL, token TEXT,
        expires INTEGER NOT NULL, attempts INTEGER NOT NULL, receipt TEXT)""")

def enqueue(c, path):
    snapshot, rows = inventory()
    if path not in rows:
        raise ValueError("Unknown proof")
    revision, blob = snapshot["revision"], rows[path]["git_blob"]
    key = hashlib.sha256((revision + "/" + path + "/" + blob).encode()).hexdigest()
    schema(c)
    c.execute("INSERT INTO external_verification_jobs VALUES(?,?,?,?,?,NULL,0,0,NULL) ON CONFLICT DO NOTHING",
              (key,path,revision,blob,"queued"))
    return key

def claim(c, key, now=None):
    schema(c)
    now = int(time.time()) if now is None else now
    token = secrets.token_hex(32)
    result = c.execute("""UPDATE external_verification_jobs
        SET state='leased',token=?,expires=?,attempts=attempts+1
        WHERE id=? AND attempts<3 AND (state='queued' OR (state='leased' AND expires<=?))""",
        (token,now+300,key,now))
    if result.rowcount != 1:
        return None
    row = c.execute("SELECT path,revision,blob,attempts FROM external_verification_jobs WHERE id=?",(key,)).fetchone()
    return dict(id=key,path=row[0],revision=row[1],git_blob=row[2],attempt=row[3],lease_token=token,expires=now+300)

def complete(c, key, token, data, now=None):
    from external_proof_integrity import inspect
    now = int(time.time()) if now is None else now
    row = c.execute("SELECT path,revision,blob FROM external_verification_jobs WHERE id=? AND state='leased' AND token=? AND expires>?",(key,token,now)).fetchone()
    if not row:
        raise ValueError("Invalid or expired lease")
    receipt = inspect(row[0],data)
    if receipt["revision"] != row[1] or receipt["git_blob"] != row[2]:
        raise ValueError("Snapshot changed")
    result = c.execute("""UPDATE external_verification_jobs SET state='integrity_checked',receipt=?,token=NULL,expires=0
        WHERE id=? AND state='leased' AND token=? AND expires>?""",(json.dumps(receipt,sort_keys=True),key,token,now))
    if result.rowcount != 1:
        raise ValueError("Lease lost")
    return receipt


def enqueue_batch(c, paths):
    """Operator-controlled integrity batch; caller owns transaction."""
    if not isinstance(paths,list) or not 1<=len(paths)<=25:
        raise ValueError("Batch must contain 1 to 25 paths")
    _, rows=inventory()
    if any(not isinstance(p,str) or p not in rows for p in paths):
        raise ValueError("Unknown proof in batch")
    return [enqueue(c,p) for p in dict.fromkeys(paths)]

def claim_next(c, now=None):
    """Claim one eligible job; expired leases can be recovered."""
    schema(c)
    now=int(time.time()) if now is None else now
    rows=c.execute("""SELECT id FROM external_verification_jobs
        WHERE attempts<3 AND (state='queued' OR (state='leased' AND expires<=?))
        ORDER BY attempts,id LIMIT 25""",(now,)).fetchall()
    for row in rows:
        job=claim(c,row[0],now)
        if job is not None:return job
    return None

def batch_status(c, now=None):
    schema(c)
    now=int(time.time()) if now is None else now
    counts={r[0]:r[1] for r in c.execute("SELECT state,count(*) FROM external_verification_jobs GROUP BY state").fetchall()}
    exhausted=c.execute("SELECT count(*) FROM external_verification_jobs WHERE state='leased' AND expires<=? AND attempts>=3",(now,)).fetchone()[0]
    return dict(counts=counts,exhausted=exhausted,formal_proof_verified=False)
