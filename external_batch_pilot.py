"""Operator-run external integrity pilot; no Lean execution or paid inference."""
import argparse
import json
import sqlite3
from contextlib import contextmanager
from external_proof_index import inventory
from external_verification_queue import enqueue_batch,batch_status
from external_batch_worker import process_batch
from external_source_fetch import fetch_source

def run(database,limit=5,snapshot_directory=None):
    if type(limit) is not int or not 1<=limit<=25:
        raise ValueError("Invalid pilot limit")
    @contextmanager
    def connection():
        c=sqlite3.connect(database,timeout=15)
        try:
            with c:yield c
        finally:c.close()
    snapshot,rows=inventory()
    paths=sorted(p for p in rows if p.startswith("proofs/Erdos396.") and rows[p]["bytes"]<=2097152)[:limit]
    if not paths:raise ValueError("No eligible pilot sources")
    with connection() as c:enqueue_batch(c,paths)
    if snapshot_directory is not None:
        from external_snapshot_source import snapshot_fetcher
        fetch=snapshot_fetcher(snapshot_directory,snapshot["revision"])
    else:
        fetch=fetch_source
    results=process_batch(connection,fetch,limit=limit)
    with connection() as c:status=batch_status(c)
    return dict(revision=snapshot["revision"],selected_paths=paths,results=results,queue=status,formal_proof_verified=False)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",required=True)
    parser.add_argument("--limit",type=int,default=5)
    parser.add_argument("--snapshot-directory")
    args=parser.parse_args()
    print(json.dumps(run(args.database,args.limit,args.snapshot_directory),indent=2))
