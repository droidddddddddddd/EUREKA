"""Persistent operator inbox; no external delivery or paid services."""
from discovery_events import discovery_events as bounded_discovery_events
import time
from discovery_lifecycle import enrich

def initialize(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS discovery_alerts(id TEXT PRIMARY KEY,discovery TEXT,mission TEXT,kind TEXT,created TEXT,acknowledged INTEGER);""")

def sync(c):
    initialize(c)
    for d in enrich(bounded_discovery_events(c)):
        c.execute("INSERT INTO discovery_alerts VALUES(?,?,?,?,?,0) ON CONFLICT(id) DO NOTHING",(d["id"],d["id"],d["mission"],"candidate_breakthrough",d["created"]))
        for i,h in enumerate(d["history"]):
            c.execute("INSERT INTO discovery_alerts VALUES(?,?,?,?,?,0) ON CONFLICT(id) DO NOTHING",(d["id"]+":"+str(i),d["id"],d["mission"],h["decision"],h["created"]))

def inbox(c):
    sync(c)
    return [dict(r) for r in c.execute("SELECT * FROM discovery_alerts ORDER BY created DESC LIMIT 200")]
