"""Deterministic finite searches, never automatic claims of novelty."""
import json
from kepler_erdos396 import search

def step(c,k,limit=1000000,chunk=100):
    if not 0<=k<=100 or not k<limit<=1000000 or not 1<=chunk<=1000:
        raise ValueError("Invalid experiment bounds")
    c.execute("""CREATE TABLE IF NOT EXISTS kepler_experiments(
        k INTEGER NOT NULL, start_n INTEGER NOT NULL, stop_n INTEGER NOT NULL,
        body TEXT NOT NULL, PRIMARY KEY(k,start_n))""")
    rows=c.execute("SELECT body FROM kepler_experiments WHERE k=? ORDER BY start_n",(k,)).fetchall()
    start=k+1
    for row in rows:
        result=json.loads(row[0])
        if result["start"]!=start:
            raise ValueError("Noncontiguous experiment ledger")
        if result["witness"] is not None:
            return {"status":"witness_found","result":result}
        start=result["stop"]+1
    if start>limit:return {"status":"range_exhausted","k":k,"limit":limit}
    result=search(k,start,min(limit,start+chunk-1))
    c.execute("INSERT INTO kepler_experiments VALUES(?,?,?,?) ON CONFLICT(k,start_n) DO NOTHING",
              (k,start,result["stop"],json.dumps(result,sort_keys=True)))
    return {"status":"witness_found" if result["witness"] is not None else "searched","result":result}
