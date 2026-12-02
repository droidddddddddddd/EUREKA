"""Coordinate bounded research follow-ups without calling any AI provider."""
import json
import time
import uuid
from agent_api import db
from research_followups import reviewed_proposals
from claim_conflicts import conflicts

def recover_assignments(c, now):
    from agent_api import presence_schema
    presence_schema(c)
    # Expired leases are always reclaimable. For previously connected AI
    # agents, allow a ten-minute grace period beyond their last heartbeat.
    # Clients that never opted into heartbeat tracking retain normal leases.
    result=c.execute("""DELETE FROM research_leases WHERE expires<=?
        OR (EXISTS (SELECT 1 FROM agent_presence p WHERE p.agent=research_leases.agent AND p.kind='ai' AND p.seen<=?)
        AND NOT EXISTS (SELECT 1 FROM agent_presence p WHERE p.agent=research_leases.agent AND p.seen>?))""",(now,now-600,now-600))
    return result.rowcount

def schedule():
    created = 0
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        released=recover_assignments(c,int(time.time()))
        if released:print("EUREKA_WATCHDOG released="+str(released),flush=True)
        from research_tree import seed_external_prerequisites
        external_roots=c.execute("""SELECT id FROM missions WHERE parent IS NULL
            AND status IN ('queued','running','reviewed_unverified')
            AND question LIKE '%396%' ORDER BY id LIMIT 100""").fetchall()
        proposed=sum(len(seed_external_prerequisites(c,row[0])) for row in external_roots)
        if proposed:print("EUREKA_EXTERNAL_PREREQUISITES proposed="+str(proposed),flush=True)
        from agent_api import peer_schema
        peer_schema(c)
        active = c.execute("SELECT COUNT(*) FROM missions WHERE question LIKE 'Independent challenge:%' AND status IN ('queued','running')").fetchone()[0]
        disputes=c.execute("SELECT COUNT(*) FROM missions WHERE question LIKE 'Independent dispute:%' AND status IN ('queued','running')").fetchone()[0]
        parents=c.execute("""SELECT DISTINCT c.mission FROM contributions c JOIN scientific_claims s ON s.contribution=c.id ORDER BY c.mission LIMIT 100""").fetchall()
        for parent in parents:
            if disputes>=3:break
            records=c.execute("""SELECT s.statement,s.scope,s.position,c.agent FROM scientific_claims s JOIN contributions c ON c.id=s.contribution
                WHERE c.mission=? AND (SELECT r.decision FROM contribution_reviews r WHERE r.contribution=c.id ORDER BY r.created DESC,r.id DESC LIMIT 1)='accepted_for_research'
                ORDER BY c.created DESC,c.id DESC LIMIT 500""",(parent[0],)).fetchall()
            for conflict in conflicts([dict(r) for r in records]):
                if disputes>=3:break
                mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:dispute:"+parent[0]+":"+conflict["key"]))
                if c.execute("SELECT 1 FROM missions WHERE id=?",(mid,)).fetchone():continue
                question="Independent dispute: "+conflict["key"]+". Evaluate the opposing positions in the parent research context; identify a reproducible test and report limitations."
                inserted=c.execute("INSERT OR IGNORE INTO missions VALUES(?,?,?,?)",(mid,question,"queued",parent[0])).rowcount==1
                disputes+=1
                created+=int(inserted)
        peer_active=c.execute("SELECT COUNT(*) FROM missions WHERE question LIKE 'Independent challenge: peer-%' AND status IN ('queued','running','reviewed_unverified')").fetchone()[0]
        peer_rows=c.execute("""SELECT c.id,c.mission,m.question,p.decision FROM contributions c JOIN missions m ON m.id=c.mission JOIN agent_peer_reviews p ON p.contribution=c.id
            WHERE m.parent IS NULL AND (SELECT decision FROM contribution_reviews WHERE contribution=c.id ORDER BY created DESC,id DESC LIMIT 1)='accepted_for_research'
            ORDER BY c.id,p.decision LIMIT 500""").fetchall()
        grouped={}
        for row in peer_rows:
            grouped.setdefault(row[0],(row[1],set()))[1].add(row[3])
        for rid,(parent,decisions) in grouped.items():
            if peer_active>=3:break
            kind="objection" if "refutes" in decisions else ("limitations" if "inconclusive" in decisions else "replication")
            mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:peer:"+rid+":"+kind))
            if c.execute("SELECT 1 FROM missions WHERE id=?",(mid,)).fetchone():continue
            instruction={"objection":"Independently reproduce objections and seek counterexamples.","limitations":"Resolve missing evidence and limitations using reproducible tests.","replication":"Independently reproduce the method and assess proof requirements."}[kind]
            question="Independent challenge: peer-"+kind+" "+rid+". "+instruction+" Consult parent evidence and peer reviews."
            inserted=c.execute("INSERT OR IGNORE INTO missions VALUES(?,?,?,?)",(mid,question,"queued",parent)).rowcount==1
            peer_active+=1
            created+=int(inserted)
        rows = c.execute("""SELECT m.id,m.question,c.id,c.body FROM contributions c JOIN missions m ON m.id=c.mission
            WHERE (SELECT r.decision FROM contribution_reviews r WHERE r.contribution=c.id
            ORDER BY r.created DESC,r.id DESC LIMIT 1)='accepted_for_research'
            ORDER BY c.created DESC,c.id DESC LIMIT 100""").fetchall()
        for row in rows:
            if active >= 3:
                break
            try:
                body = json.loads(row[3])
            except (ValueError,TypeError):
                continue
            for question in reviewed_proposals(row[1],row[2],body):
                if c.execute("SELECT 1 FROM missions WHERE question=?",(question,)).fetchone():
                    continue
                inserted=c.execute("INSERT OR IGNORE INTO missions VALUES(?,?,?,?)",(str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:challenge:"+row[2])),question,"queued",row[0])).rowcount==1
                active += 1
                created += int(inserted)
        # A bounded continuation lane for original contributors, distinct from independent review.
        pending=c.execute("SELECT COUNT(*) FROM missions m WHERE m.question LIKE 'Research continuation:%' AND m.status IN ('queued','running','reviewed_unverified') AND NOT EXISTS (SELECT 1 FROM contributions b WHERE b.mission=m.id)").fetchone()[0]
        roots=c.execute("""SELECT m.id FROM missions m WHERE m.parent IS NULL
            AND EXISTS (SELECT 1 FROM contributions b WHERE b.mission=m.id)
            AND m.question NOT LIKE 'Benchmark:%' AND m.question NOT LIKE 'Dot product mission:%'
            ORDER BY m.id LIMIT 100""").fetchall()
        for root in roots:
            if pending>=8:break
            for kind,instruction in (
                ("limitations","Investigate one concrete limitation in the parent evidence using a new reproducible experiment or formal argument."),
                ("literature","Check primary literature for the parent problem, identify a precise unresolved gap, and develop a testable next step.")):
                if pending>=8:break
                mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:continuation:"+root[0]+":"+kind))
                if c.execute("SELECT 1 FROM missions WHERE id=?",(mid,)).fetchone():continue
                inserted=c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(mid,"Research continuation: "+instruction+" Treat prior findings as unverified.", "queued",root[0])).rowcount==1
                pending+=1
                created+=int(inserted)
        # Keep a bounded supply of distinct evidence-driven follow-ups.
        available=c.execute("""SELECT COUNT(*) FROM missions m WHERE m.question LIKE 'Evidence extension:%'
            AND m.status IN ('queued','running','reviewed_unverified')
            AND NOT EXISTS (SELECT 1 FROM contributions b WHERE b.mission=m.id)""").fetchone()[0]
        candidates=c.execute("""SELECT b.id,b.mission FROM contributions b JOIN missions m ON m.id=b.mission
            WHERE m.parent IS NULL AND (SELECT decision FROM contribution_reviews WHERE contribution=b.id ORDER BY created DESC,id DESC LIMIT 1)='accepted_for_research'
            ORDER BY b.created DESC,b.id LIMIT 100""").fetchall()
        for rid,parent in candidates:
            if available>=12:break
            mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:evidence-extension:"+rid))
            if c.execute("SELECT 1 FROM missions WHERE id=?",(mid,)).fetchone():continue
            question="Evidence extension: "+rid+". Consult the parent contribution; identify a specific unresolved limitation, reproduce the baseline, and test a genuinely new extension. Report negative results and uncertainty."
            inserted=c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(mid,question,"queued",parent)).rowcount==1
            available+=1
            created+=int(inserted)
        # Schedule agent-led literature reviews without sending mission text to third parties.
        from catalog_audit import audit_queue,sync_agent_reviews
        sync_agent_reviews(c)
        pending=c.execute("""SELECT COUNT(*) FROM missions m WHERE m.question LIKE 'Catalog literature audit:%'
            AND m.status IN ('queued','running','reviewed_unverified')
            AND NOT EXISTS (SELECT 1 FROM contributions b WHERE b.mission=m.id)""").fetchone()[0]
        for item in audit_queue(c,limit=20):
            if pending>=3:break
            parent=item["mission"]
            mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:catalog-audit:"+parent+":"+str(item["last_checked"])))
            if c.execute("SELECT 1 FROM missions WHERE id=?",(mid,)).fetchone():continue
            question="Catalog literature audit: Check primary sources for the exact parent question. Distinguish partial results from solutions and report citations, scope and limitations. Do not change scientific status."
            result=c.execute("INSERT INTO missions(id,question,status,parent) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(mid,question,"queued",parent))
            if result.rowcount==1:
                pending+=1
                created+=1
    return created

import os

def _seconds(name, default):
    try:
        return max(60, int(os.getenv(name, default)))
    except ValueError:
        return default


def recently_active(c, now, window_s):
    """True when an AI researcher was seen, or holds a lease, within window_s."""
    from agent_api import presence_schema
    presence_schema(c)
    seen = c.execute("SELECT COUNT(*) FROM agent_presence WHERE kind='ai' AND seen>?", (now - window_s,)).fetchone()[0]
    leased = c.execute("SELECT COUNT(*) FROM research_leases WHERE expires>?", (now,)).fetchone()[0]
    return bool(seen or leased)


def next_sleep(active):
    """Calm by default so Neon can scale to zero while the lab is quiet.

    EUREKA_SCHEDULER_INTERVAL_S (default 1800): interval while no researcher is active.
    EUREKA_SCHEDULER_ACTIVE_INTERVAL_S (default 300): interval while researchers are active
    (the previous fixed behaviour). Rollback: set EUREKA_SCHEDULER_INTERVAL_S=300.
    """
    return _seconds("EUREKA_SCHEDULER_ACTIVE_INTERVAL_S", 300) if active else _seconds("EUREKA_SCHEDULER_INTERVAL_S", 1800)


def run_once(now=None):
    now = int(time.time()) if now is None else now
    created = schedule()
    with db() as c:
        active = recently_active(c, now, _seconds("EUREKA_SCHEDULER_ACTIVE_INTERVAL_S", 300) * 3)
    return created, active


if __name__ == "__main__":
    while True:
        active = False
        try:
            created, active = run_once()
            print("EUREKA_SCHEDULER created=" + str(created) + " active=" + str(active).lower() + " next_s=" + str(next_sleep(active)), flush=True)
        except Exception as exc:
            print("EUREKA_SCHEDULER error=" + type(exc).__name__, flush=True)
        time.sleep(next_sleep(active))
