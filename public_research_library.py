"""Public catalog of explicitly authorized reports; full text remains private pending screening."""
import re,json
from publication_registry import schema

def catalog(c):
    schema(c)
    rows=c.execute("SELECT p.id,p.created FROM publication_registry p LEFT JOIN publication_withdrawals w ON p.id=w.publication WHERE w.publication IS NULL ORDER BY p.created DESC,p.id LIMIT 100").fetchall()
    return [dict(id=r[0],created=r[1],title="Preliminary research report "+r[0][:12],status="authorized_unverified_report",scientifically_verified=False,full_text_public=False) for r in rows]

def entry(c,pid):
    if not re.fullmatch(r"[0-9a-f]{64}",pid):return None
    schema(c)
    row=c.execute("SELECT p.id,p.created,w.publication FROM publication_registry p LEFT JOIN publication_withdrawals w ON p.id=w.publication WHERE p.id=?",(pid,)).fetchone()
    if not row:return None
    return dict(id=row[0],created=row[1],title="Preliminary research report "+row[0][:12],status="withdrawn" if row[2] else "authorized_unverified_report",scientifically_verified=False,full_text_public=False)
