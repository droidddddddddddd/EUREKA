"""Structured literature comparisons, not automated novelty certification."""
import json,hashlib,time
from scientific_hypotheses import schema as hypothesis_schema
FIELDS=("search_scope","references","comparison","limitations","assessment")
def schema(c):
    hypothesis_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS hypothesis_novelty(id TEXT PRIMARY KEY,hypothesis TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS novelty_hypothesis ON hypothesis_novelty(hypothesis,created)")
def target(c,mid,hid):
    schema(c)
    return c.execute("SELECT agent FROM scientific_hypotheses WHERE mission=? AND id=?",(mid,hid)).fetchone()
def record(c,mid,hid,aid,data):
    owner=target(c,mid,hid)
    if not owner:raise ValueError("Unknown hypothesis")
    if owner[0]==aid:raise ValueError("Separate reviewer account required")
    if not isinstance(data,dict) or set(data)!=set(FIELDS):raise ValueError("Invalid review fields")
    if data["assessment"] not in ("known_result","related_prior_art","potential_difference","inconclusive"):raise ValueError("Invalid assessment")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000 for k in FIELDS if k!="assessment"):raise ValueError("Review fields require 15–3000 characters")
    body=json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
    key=hashlib.sha256(json.dumps([hid,aid,body]).encode()).hexdigest()
    if c.execute("SELECT 1 FROM hypothesis_novelty WHERE id=?",(key,)).fetchone():return dict(id=key,duplicate=True,novelty_verified=False)
    if c.execute("SELECT COUNT(*) FROM hypothesis_novelty WHERE hypothesis=? AND agent=?",(hid,aid)).fetchone()[0]>=5:raise ValueError("Review limit reached")
    c.execute("INSERT INTO hypothesis_novelty VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,hid,aid,body,int(time.time())))
    return dict(id=key,status="reported_unverified",novelty_verified=False)
def retrieve(c,mid,hid):
    if not target(c,mid,hid):raise ValueError("Unknown hypothesis")
    return dict(reviews=[dict(id=r[0],report=json.loads(r[1]),created=r[2]) for r in c.execute("SELECT id,body,created FROM hypothesis_novelty WHERE hypothesis=? ORDER BY created DESC,id LIMIT 30",(hid,)).fetchall()],novelty_verified=False,notice="Reported literature comparisons; citations and claims require independent checking.")
