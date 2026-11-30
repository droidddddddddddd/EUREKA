"""Operator-only receipt storage. Caller controls transaction and credentials."""
import hashlib
from external_replay_receipts import authenticate, canonical

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS external_replay_ledger(original_sha256 TEXT, reviewer TEXT, receipt_sha256 TEXT, body TEXT, signature TEXT, PRIMARY KEY(original_sha256,reviewer))")

def record(c,original,payload,signature,reviewer,key,compiler_key):
    result=authenticate(original,payload,signature,reviewer,key,compiler_key)
    schema(c)
    digest=hashlib.sha256(canonical(original)).hexdigest()
    body=canonical(payload).decode()
    c.execute("INSERT INTO external_replay_ledger VALUES(?,?,?,?,?) ON CONFLICT(original_sha256,reviewer) DO NOTHING",(digest,reviewer,result["receipt_sha256"],body,signature))
    stored=c.execute("SELECT body,signature FROM external_replay_ledger WHERE original_sha256=? AND reviewer=?",(digest,reviewer)).fetchone()
    if not stored or stored[0]!=body or stored[1]!=signature:
        raise ValueError("Conflicting immutable replay receipt")
    return result

def summary(c,original_sha256):
    schema(c)
    rows=c.execute("SELECT reviewer,receipt_sha256 FROM external_replay_ledger WHERE original_sha256=? ORDER BY reviewer",(original_sha256,)).fetchall()
    return {"original_sha256":original_sha256,"recorded_receipts":[{"reviewer":r[0],"receipt_sha256":r[1]} for r in rows],
            "formal_proof_verified":False,"operator_independence_verified":False,"championship_points":0}
