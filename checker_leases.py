"""Transactional checker lease primitives; caller owns transaction."""
import time,secrets,hmac
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS checker_leases(artifact TEXT PRIMARY KEY,token TEXT NOT NULL,expires INTEGER NOT NULL,attempts INTEGER NOT NULL)")
def claim(c,artifact,now=None):
    schema(c)
    now=int(time.time()) if now is None else now
    if c.execute("SELECT 1 FROM formal_checker_reports WHERE artifact=?",(artifact,)).fetchone():return None
    old=c.execute("SELECT expires,attempts FROM checker_leases WHERE artifact=?",(artifact,)).fetchone()
    if old and (old[0]>now or old[1]>=3):return None
    token=secrets.token_hex(32)
    attempts=old[1]+1 if old else 1
    expires=now+min(3600,300*attempts)
    c.execute("INSERT INTO checker_leases VALUES(?,?,?,?) ON CONFLICT(artifact) DO UPDATE SET token=excluded.token,expires=excluded.expires,attempts=excluded.attempts",(artifact,token,expires,attempts))
    return dict(lease_token=token,lease_expires=expires,attempt=attempts)
def validate(c,artifact,token,now=None):
    schema(c)
    now=int(time.time()) if now is None else now
    row=c.execute("SELECT token,expires FROM checker_leases WHERE artifact=?",(artifact,)).fetchone()
    if not row or not isinstance(token,str) or not hmac.compare_digest(row[0],token) or row[1]<=now:raise ValueError("Invalid or expired checker lease")
