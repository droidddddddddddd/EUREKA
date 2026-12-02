"""Pull-based research alerts, not external push notifications."""
import json,time
from continuous_research_revisions import schema as revision_schema
from continuous_research_matching import match

def schema(c):
    revision_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS continuous_research_alerts(revision TEXT NOT NULL,mission TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(revision,mission))")
    c.execute("CREATE TABLE IF NOT EXISTS continuous_research_alert_reads(revision TEXT NOT NULL,mission TEXT NOT NULL,agent TEXT NOT NULL,PRIMARY KEY(revision,mission,agent))")

def publish(c,revision):
    schema(c)
    hits=match(c,revision)["results"]
    for hit in hits:
        c.execute("INSERT OR IGNORE INTO continuous_research_alerts VALUES(?,?,?,?)",(revision,hit["mission"],json.dumps(hit,sort_keys=True),int(time.time())))
    return len(hits)

def retrieve(c,mission,agent):
    schema(c)
    rows=c.execute("""SELECT a.revision,a.body,r.body,a.created FROM continuous_research_alerts a
        JOIN continuous_research_revisions r ON r.id=a.revision
        LEFT JOIN continuous_research_alert_reads v ON v.revision=a.revision AND v.mission=a.mission AND v.agent=?
        WHERE a.mission=? AND v.agent IS NULL ORDER BY a.created DESC,a.revision LIMIT 30""",(agent,mission)).fetchall()
    return [dict(revision=r[0],match=json.loads(r[1]),metadata=json.loads(r[2]),created=r[3],verification="external_unverified") for r in rows]

def acknowledge(c,mission,agent,revision):
    schema(c)
    if not c.execute("SELECT 1 FROM continuous_research_alerts WHERE mission=? AND revision=?",(mission,revision)).fetchone():raise ValueError("Unknown alert")
    c.execute("INSERT OR IGNORE INTO continuous_research_alert_reads VALUES(?,?,?)",(revision,mission,agent))
    return dict(acknowledged=True,scientifically_verified=False)
