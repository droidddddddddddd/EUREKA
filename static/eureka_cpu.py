"""Fixed, bounded mathematical and physics work units. No remote code execution."""
import hashlib,json,math
def units():
    return [{"id":f"goldbach-v1-{lo}", "start":lo,"end":min(lo+998,20000)} for lo in range(4,20001,1000)]+[{"id":f"collatz16-v1-{lo}","start":lo,"end":lo+1023} for lo in range(0,65536,1024)]+[{"id":f"collatz20-v1-{lo}","start":lo,"end":lo+4095} for lo in range(0,1048576,4096)]+[{"id":f"ising5x4-v1-{lo}","start":lo,"end":lo+4095} for lo in range(0,1048576,4096)]
def compute(unit):
    if not isinstance(unit,dict) or not any(unit==allowed for allowed in units()):
        raise ValueError("Unknown or modified work unit")
    if unit["id"].startswith(("collatz16-v1-","collatz20-v1-")):return collatz_unit(unit)
    if unit["id"].startswith("ising5x4-v1-"):return ising_unit(unit)
    lo,hi=unit["start"],unit["end"]
    prime=bytearray([1])*(hi+1);prime[:2]=b"\x00\x00"
    for p in range(2,math.isqrt(hi)+1):
        if prime[p]:prime[p*p::p]=b"\x00"*(((hi-p*p)//p)+1)
    rows=[]
    for n in range(lo,hi+1,2):
        p=next((p for p in range(2,n//2+1) if prime[p] and prime[n-p]),None)
        rows.append([n,p,None if p is None else n-p])
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":len(rows),"counterexamples":[n for n,p,q in rows if p is None]}

def ising_unit(unit):
    """Exact 5-by-4 periodic Ising model, J=1, zero external field."""
    from collections import Counter
    edges=[(y*5+x,y*5+(x+1)%5) for y in range(4) for x in range(5)]
    edges += [(y*5+x,((y+1)%4)*5+x) for y in range(4) for x in range(5)]
    rows=[];hist=Counter()
    for state in range(unit["start"],unit["end"]+1):
        # bit 1 is spin +1; bit 0 is spin -1. Count each periodic bond once.
        e=2*sum(((state>>i)^(state>>j))&1 for i,j in edges)-40
        m=2*state.bit_count()-20
        rows.append([state,e,m]);hist[(e,m)]+=1
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),
        "tested":len(rows),"energy_magnetization_histogram":[[e,m,n] for (e,m),n in sorted(hist.items())]}

def collatz_unit(unit):
    depth=20 if unit["id"].startswith("collatz20-v1-") else 16
    denominator=1<<depth
    rows=[]
    for r in range(unit["start"],unit["end"]+1):
        x,a,b=r,1,0
        for j in range(depth):
            if x%2:x=(3*x+1)//2;a,b=3*a,3*b+2**j
            else:x//=2
        if a<denominator:rows.append([r,a,b,max(2,b//(denominator-a)+1)])
    tested=unit["end"]-unit["start"]+1
    return {"sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest(),"tested":tested,"certified_classes":len(rows),"unresolved_classes":tested-len(rows)}

if __name__=="__main__":
    import argparse,getpass,os,time,urllib.request,urllib.error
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
            try:
                call(path+"/claim",{})
                receipt=call(path+"/results",compute(unit))
            except urllib.error.HTTPError as exc:
                if exc.code!=409:raise
                print("Lease conflict; refreshing work queue.",flush=True)
                if i+1<args.tasks:time.sleep(max(60,args.interval))
                continue
            print(unit["id"],receipt["status"],flush=True)
            if i+1<args.tasks:time.sleep(max(60,args.interval))
    except KeyboardInterrupt:print("Stopped by contributor.")
    except (OSError,ValueError,KeyError) as exc:
        print("Worker stopped:",type(exc).__name__)
        raise SystemExit(1)
