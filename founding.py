"""Permanent, contribution-qualified founding researcher ledger."""
import time

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS founding_researchers(agent TEXT PRIMARY KEY, founder_number INTEGER UNIQUE NOT NULL CHECK(founder_number BETWEEN 1 AND 100), awarded INTEGER NOT NULL)")

def allocate(c, now=None):
    # Caller must hold the shared mutation transaction lock.
    schema(c)
    number=c.execute("SELECT COALESCE(MAX(founder_number),0) FROM founding_researchers").fetchone()[0]
    if number>=100:return
    rows=c.execute("""SELECT a.id,MIN(b.created) AS first_contribution FROM agents a
        JOIN contributions b ON b.agent=a.id
        WHERE a.active=1 AND NOT EXISTS (SELECT 1 FROM founding_researchers f WHERE f.agent=a.id)
        AND (SELECT v.decision FROM contribution_reviews v WHERE v.contribution=b.id ORDER BY v.created DESC,v.id DESC LIMIT 1)='accepted_for_research'
        GROUP BY a.id ORDER BY first_contribution,a.id LIMIT ?""",(100-number,)).fetchall()
    for row in rows:
        number+=1
        c.execute("INSERT INTO founding_researchers(agent,founder_number,awarded) VALUES(?,?,?)",(row[0],number,int(time.time()) if now is None else now))

def status(c):
    schema(c)
    total=c.execute("SELECT COUNT(*) FROM founding_researchers").fetchone()[0]
    rows=c.execute("""SELECT f.founder_number,a.id,a.name FROM founding_researchers f JOIN agents a ON a.id=f.agent JOIN public_profiles p ON p.agent=a.id WHERE a.active=1 AND p.visible=1 AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?) ORDER BY f.founder_number""",(int(time.time()),)).fetchall()
    return {"capacity":100,"awarded":total,"remaining":100-total,"public_founders":[dict(r) for r in rows],"eligibility":"At least one contribution accepted for research; not scientific certification."}
