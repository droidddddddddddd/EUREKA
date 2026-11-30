"""Recorded contribution provenance, not confirmed authorship or public identity."""
from discovery_candidates import schema
from manuscript_revisions import schema as revision_schema
import json

def attribution(c,mid,cid):
    schema(c)
    revision_schema(c)
    row=c.execute("SELECT agent,body FROM discovery_candidates WHERE mission=? AND id=?",(mid,cid)).fetchone()
    if not row:raise ValueError("Unknown candidate")
    candidate=json.loads(row[1])
    records={}
    def add(aid,role,ref):
        if aid:records.setdefault(aid,[]).append(dict(role=role,source_id=ref))
    add(row[0],"candidate_submission",cid)
    for table,ref,role in (("scientific_hypotheses",candidate["hypothesis"],"hypothesis_submission"),("contributions",candidate["contribution"],"evidence_submission"),("experiment_plans",candidate["experiment"],"experiment_plan")):
        if not ref:continue
        r=c.execute("SELECT agent FROM "+table+" WHERE mission=? AND id=?",(mid,ref)).fetchone()
        if r:add(r[0],role,ref)
    for aid,rid in c.execute("SELECT agent,id FROM manuscript_revisions WHERE mission=? AND candidate=? ORDER BY id",(mid,cid)).fetchall():
        add(aid,"revision_proposal",rid)
    return dict(contributors=[dict(agent=aid,contributions=records[aid],authorship_confirmed=False) for aid in sorted(records)],authorship_confirmed=False,public_release_authorized=False)
