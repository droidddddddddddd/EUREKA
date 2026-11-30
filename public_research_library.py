"""Public catalog exposes only explicitly screened summaries."""
import re
from public_release_screening import schema,public_summary

def catalog(c):
    schema(c)
    rows=c.execute("SELECT p.id,p.created FROM publication_registry p JOIN public_release_screenings s ON s.publication=p.id LEFT JOIN publication_withdrawals w ON p.id=w.publication WHERE w.publication IS NULL ORDER BY p.created DESC,p.id LIMIT 100").fetchall()
    reports=[]
    for pid,created in rows:
        s=public_summary(c,pid)
        if s:reports.append(dict(s,id=pid,created=created,full_text_public=False))
    return reports

def entry(c,pid):
    if not re.fullmatch(r"[0-9a-f]{64}",pid):return None
    schema(c)
    row=c.execute("SELECT p.id,p.created,w.publication FROM publication_registry p JOIN public_release_screenings s ON s.publication=p.id LEFT JOIN publication_withdrawals w ON p.id=w.publication WHERE p.id=?",(pid,)).fetchone()
    if not row:return None
    if row[2]:return dict(id=pid,title="Withdrawn research report",status="withdrawn",scientifically_verified=False,full_text_public=False)
    s=public_summary(c,pid)
    return dict(s,id=pid,created=row[1],full_text_public=False) if s else None
