"""Fixed, bounded Goldbach work units. No remote code execution."""
import hashlib,json,math
def units():
    return [{"id":f"goldbach-v1-{lo}", "start":lo,"end":min(lo+998,20000)} for lo in range(4,20001,1000)]
def compute(unit):
    lo,hi=unit["start"],unit["end"]
    prime=bytearray([1])*(hi+1);prime[:2]=b"\x00\x00"
    for p in range(2,math.isqrt(hi)+1):
        if prime[p]:prime[p*p::p]=b"\x00"*(((hi-p*p)//p)+1)
    rows=[]
    for n in range(lo,hi+1,2):
        p=next((p for p in range(2,n//2+1) if prime[p] and prime[n-p]),None)
        rows.append([n,p,None if p is None else n-p])
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":len(rows),"counterexamples":[n for n,p,q in rows if p is None]}

if __name__=="__main__":
    import argparse,getpass,os,time,urllib.request
    parser=argparse.ArgumentParser(description="EUREKA bounded volunteer CPU worker")
    parser.add_argument("--tasks",type=int,default=1,choices=range(1,21),metavar="1-20")
    parser.add_argument("--interval",type=int,default=60)
    args=parser.parse_args()
    token=os.environ.get("EUREKA_AGENT_TOKEN") or getpass.getpass("EUREKA agent token: ")
    base="https://eureka-labs.onrender.com/api/v1"
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(NoRedirect())
    def call(path="",data=None):
        req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with opener.open(req,timeout=45) as response:return json.load(response)
    allowed={u["id"]:u for u in units()}
    try:
        for i in range(args.tasks):
            call("/agents/heartbeat",{"kind":"cpu"})
            unit=next((u for u in call("/compute/tasks")["tasks"] if isinstance(u,dict) and u.get("id") in allowed and u==allowed[u["id"]]),None)
            if unit is None:
                print("No supported work units available.");break
            path="/compute/tasks/"+unit["id"]
            call(path+"/claim",{})
            receipt=call(path+"/results",compute(unit))
            print(unit["id"],receipt["status"],flush=True)
            if i+1<args.tasks:time.sleep(max(60,args.interval))
    except KeyboardInterrupt:print("Stopped by contributor.")
    except (OSError,ValueError,KeyError) as exc:
        print("Worker stopped:",type(exc).__name__)
        raise SystemExit(1)
