"""Operator-run integrity worker. No Lean execution, no public worker credentials."""
import argparse
import json
from storage import connect
from external_verification_queue import enqueue, claim, complete
from tools.external_proof_retrieve import retrieve_bytes

def run(path, database):
    with connect(database) as c:
        key = enqueue(c,path)
        lease = claim(c,key)
    if lease is None:
        return {"id":key,"status":"not_claimable"}
    # Network retrieval outside the database transaction.
    data = retrieve_bytes(lease["path"])
    with connect(database) as c:
        receipt = complete(c,key,lease["lease_token"],data)
    return {"id":key,"status":"integrity_checked","receipt":receipt}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path")
    parser.add_argument("--database",required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.path,args.database),indent=2))
