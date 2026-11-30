"""Persistent public metadata cache and global outbound request budget."""
import json,time
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS bibliographic_cache(kind TEXT,identifier TEXT,body TEXT,expires INTEGER,PRIMARY KEY(kind,identifier))")
    c.execute("CREATE TABLE IF NOT EXISTS bibliographic_budget(id INTEGER PRIMARY KEY,next_request INTEGER)")
def cached(c,kind,identifier,now=None):
    now=int(time.time()) if now is None else now
    row=c.execute("SELECT body FROM bibliographic_cache WHERE kind=? AND identifier=? AND expires>?",(kind,identifier,now)).fetchone()
    return json.loads(row[0]) if row else None
def reserve(c,now=None):
    now=int(time.time()) if now is None else now
    c.execute("INSERT INTO bibliographic_budget VALUES(1,0) ON CONFLICT DO NOTHING")
    row=c.execute("UPDATE bibliographic_budget SET next_request=? WHERE id=1 AND next_request<=? RETURNING id",(now+15,now)).fetchone()
    return bool(row)
def store(c,result,now=None):
    now=int(time.time()) if now is None else now
    ttl={"metadata_located":604800,"not_located_by_provider":86400,"service_unavailable":300}[result["status"]]
    c.execute("INSERT INTO bibliographic_cache VALUES(?,?,?,?) ON CONFLICT(kind,identifier) DO UPDATE SET body=excluded.body,expires=excluded.expires",(result["kind"],result["identifier"],json.dumps(result,sort_keys=True),now+ttl))
