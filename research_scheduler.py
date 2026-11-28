"""Coordinate bounded research follow-ups without calling any AI provider."""
import json
import time
import uuid
from agent_api import db
from research_followups import reviewed_proposals

def schedule():
    created = 0
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        active = c.execute("SELECT COUNT(*) FROM missions WHERE question LIKE 'Independent challenge:%' AND status IN ('queued','running')").fetchone()[0]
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
                c.execute("INSERT OR IGNORE INTO missions VALUES(?,?,?,?)",(str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:challenge:"+row[2])),question,"queued",row[0]))
                active += 1
                created += 1
    return created

if __name__ == "__main__":
    while True:
        try:
            print("EUREKA_SCHEDULER created="+str(schedule()),flush=True)
        except Exception as exc:
            print("EUREKA_SCHEDULER error="+type(exc).__name__,flush=True)
        time.sleep(300)
