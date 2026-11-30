"""Operator-only recovery; never deletes proofs or verification reports."""
import argparse,json,time
from engine import connect
from checker_leases import schema
from formal_checker import report_schema
def quarantined(c,now=None):
    schema(c)
    report_schema(c)
    now=int(time.time()) if now is None else now
    return [dict(artifact=r[0],attempts=r[1],expired=r[2]) for r in c.execute("""SELECT l.artifact,l.attempts,l.expires FROM checker_leases l LEFT JOIN formal_checker_reports r ON r.artifact=l.artifact WHERE r.artifact IS NULL AND l.attempts>=3 AND l.expires<=? ORDER BY l.expires LIMIT 100""",(now,)).fetchall()]
def retry(c,artifact,now=None):
    now=int(time.time()) if now is None else now
    schema(c)
    report_schema(c)
    result=c.execute("""UPDATE checker_leases SET attempts=0,expires=0 WHERE artifact=? AND attempts>=3 AND expires<=? AND NOT EXISTS(SELECT 1 FROM formal_checker_reports WHERE artifact=?)""",(artifact,now,artifact))
    return result.rowcount==1
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--retry")
    a=p.parse_args()
    with connect() as c:
        schema(c)
        report_schema(c)
        c.execute("BEGIN IMMEDIATE")
        print(json.dumps({"requeued":retry(c,a.retry)} if a.retry else quarantined(c)))
