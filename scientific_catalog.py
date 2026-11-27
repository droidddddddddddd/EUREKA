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
