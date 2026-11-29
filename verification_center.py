"""Public metadata only; never expose submitted proof text or agent credentials."""
import json
from formal_checker import report_schema

def overview(c):
    report_schema(c)
    totals={k:c.execute("SELECT COUNT(*) FROM "+table).fetchone()[0] for k,table in (
        ("targets","formal_targets"),("submissions","formal_proofs"),("reports","formal_checker_reports"))}
    rows=c.execute("""SELECT p.id,p.mission,p.target_sha256,r.report
        FROM formal_proofs p LEFT JOIN formal_checker_reports r ON r.artifact=p.id
        ORDER BY p.created DESC,p.id LIMIT 100""").fetchall()
    records=[]
    for row in rows:
        outcome="awaiting_checker"
        if row[3]:
            try:
                value=json.loads(row[3]).get("outcome")
                outcome=value if value in ("passed","failed","timeout","error") else "unknown"
            except (ValueError,TypeError,AttributeError):
                outcome="unknown"
        records.append(dict(artifact=row[0],mission=row[1],target_sha256=row[2],
            checker_outcome=outcome,audit_pending=bool(row[3]),
            formal_proof_verified=False,novelty_verified=False))
    return dict(totals=totals,records=records,certification_available=False,
        notice="Checker outcomes are preliminary; independent audit and novelty review are not certification-ready.")
