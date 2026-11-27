"""Bounded, opt-in NASA Exoplanet Archive catalog snapshot."""
import json,hashlib,urllib.request,urllib.parse,datetime,math
BASE="https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
QUERY="SELECT TOP 100 pl_name,hostname,pl_orbper,pl_rade FROM pscomppars WHERE pl_orbper IS NOT NULL AND pl_rade IS NOT NULL ORDER BY pl_name"
URL=BASE+"?"+urllib.parse.urlencode({"query":QUERY,"format":"json"})
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def parse(raw):
    rows=json.loads(raw)
    if not isinstance(rows,list) or not 1<=len(rows)<=100:raise ValueError("Unexpected catalog size")
    for r in rows:
        if not isinstance(r,dict) or not all(isinstance(r.get(k),str) and r[k] for k in ("pl_name","hostname")):raise ValueError("Invalid identity")
        for k in ("pl_orbper","pl_rade"):
            v=r.get(k)
            if type(v) not in (int,float) or not math.isfinite(v) or v<=0:raise ValueError("Invalid measurement")
    return {"source":BASE,"query":QUERY,"sha256":hashlib.sha256(raw).hexdigest(),"rows":rows,"row_count":len(rows),"limitations":"Alphabetical bounded catalog sample, not representative; published catalog parameters, not raw telescope observations or new discoveries."}
def fetch():
    with urllib.request.build_opener(NoRedirect()).open(URL,timeout=20) as response:
        raw=response.read(262145)
    if len(raw)>262144:raise ValueError("Snapshot too large")
    result=parse(raw)
    result["retrieved_at"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    return result
if __name__=="__main__":
    print(json.dumps(fetch(),sort_keys=True,allow_nan=False))

def screen(snapshot):
    import statistics
    rows=snapshot["rows"]
    flags=[]
    if len(rows)>=20:
        for key in ("pl_orbper","pl_rade"):
            values=[math.log10(r[key]) for r in rows]
            median=statistics.median(values)
            mad=statistics.median(abs(v-median) for v in values)
            if mad==0:continue
            for row,v in zip(rows,values):
                z=.67448975*(v-median)/mad
                if abs(z)>=3.5:
                    flags.append({"planet":row["pl_name"],"parameter":key,"value":row[key],"robust_z":round(z,4)})
    return {"experiment":"Published exoplanet catalog screening","snapshot":snapshot,"flags":flags,"method":"Median absolute deviation screening of log10 orbital period and radius; absolute robust z threshold 3.5; minimum 20 rows.","limitations":"Nonrepresentative alphabetical sample; flags may reflect selection effects or known unusual planets, not errors or discoveries.","formal_proof":False,"novelty_verified":False}
QUESTION="Astronomy catalog screening: Investigate unusual published orbital periods and planetary radii in a bounded NASA Exoplanet Archive sample; assess selection effects and known explanations."
def ingest_once(connect,submit,record):
    with connect() as c:
        row=c.execute("SELECT id FROM missions WHERE question=?",(QUESTION,)).fetchone()
    if not row:
        submit(QUESTION)
        return
    mid=row[0]
    with connect() as c:
        if c.execute("SELECT 1 FROM events WHERE mission=? AND role='Bounded computational evidence'",(mid,)).fetchone():return
    record(mid,"Bounded computational evidence",json.dumps(screen(fetch()),sort_keys=True,allow_nan=False))
