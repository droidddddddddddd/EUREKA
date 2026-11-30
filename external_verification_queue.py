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
