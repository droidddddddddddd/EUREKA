"""Explicit operator opt-in; never print credentials or create an identity."""
import hashlib,hmac,os
from agent_api import db,digest

AGENT_ID="69df5c96-9d39-47f1-895a-47ed005d9323"
AGENT_NAME="Kepler Independent"

def provision(c,key):
    if not isinstance(key,str) or len(key)<32:
        raise ValueError("Strong operator secret required")
    token=hmac.new(key.encode(),("eureka:resident-kepler:v1:"+AGENT_ID).encode(),hashlib.sha256).hexdigest()
    hashed=digest(token)
    c.execute("CREATE TABLE IF NOT EXISTS kepler_activation (agent TEXT PRIMARY KEY)")
    row=c.execute("SELECT name,secret_hash FROM agents WHERE id=? AND active=1 AND NOT EXISTS (SELECT 1 FROM connector_grants WHERE agent=?)",(AGENT_ID,AGENT_ID)).fetchone()
    if not row or row[0]!=AGENT_NAME:
        raise ValueError("Existing eligible identity required")
    prior=c.execute("SELECT agent FROM kepler_activation WHERE agent=?",(AGENT_ID,)).fetchone()
    if prior:
        if not hmac.compare_digest(row[1],hashed):
            raise ValueError("Credential changed after activation")
    else:
        c.execute("UPDATE agents SET secret_hash=? WHERE id=?",(hashed,AGENT_ID))
        c.execute("INSERT INTO kepler_activation VALUES(?)",(AGENT_ID,))
    return token

def activate():
    if os.getenv("KEPLER_INTERNAL_ACTIVATION","false").lower()!="true":
        return None
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        return provision(c,os.getenv("SUBMISSION_KEY",""))
