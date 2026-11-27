import os, json, hashlib
from flask import Flask, request, jsonify, render_template_string
from engine import connect, submit
from agent_api import api
app=Flask(__name__)
app.register_blueprint(api)
from treasury import api as treasury_api
app.register_blueprint(treasury_api)
@app.get("/api/health")
def health():
    try:
        with connect() as c:
            c.execute("SELECT 1").fetchone()
        return jsonify(status="ok",storage="postgresql" if os.getenv("DATABASE_URL") else "sqlite",live_research=os.getenv("LIVE_RESEARCH","false").lower()=="true")
    except Exception:
        return jsonify(status="database_unavailable"),503
@app.get("/api/research")
def research():
    with connect() as c:
        return jsonify(missions=[dict(x) for x in c.execute("SELECT * FROM missions ORDER BY rowid DESC LIMIT 100")],events=[dict(x) for x in c.execute("SELECT * FROM events ORDER BY id DESC LIMIT 100")])
@app.get("/api/evidence/<mid>")
def evidence(mid):
    with connect() as c:
        m=c.execute("SELECT * FROM missions WHERE id=?",(mid,)).fetchone()
        if not m:return jsonify(error="Mission not found"),404
        events=[dict(x) for x in c.execute("SELECT * FROM events WHERE mission=? ORDER BY id",(mid,))]
    checks=[]
    for e in events:
        if e["role"]!="Verification":continue
        try:
            report=json.loads(e["body"])
            digest=report.pop("sha256",None)
            actual=hashlib.sha256(json.dumps(report,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            checks.append({"integrity_matches":digest==actual,"diagnostic_checks_passed":report.get("checks_passed"),"formal_proof_verified":False,"novelty_verified":False})
        except (ValueError,TypeError,AttributeError):checks.append({"integrity_matches":False})
    package={"mission":dict(m),"events":events,"verification":checks,"disclaimer":"Integrity hashes detect changes; they do not establish scientific correctness. Numerical checks are not formal proofs."}
    package["package_sha256"]=hashlib.sha256(json.dumps(package,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return jsonify(package)
@app.post("/api/theories")
def theories():
    if not os.getenv("SUBMISSION_KEY") or request.headers.get("Authorization")!="Bearer "+os.environ["SUBMISSION_KEY"]:
        return jsonify(error="Submission authorization required"),403
    q=(request.get_json(silent=True) or {}).get("question")
    if not isinstance(q,str) or not 10<=len(q.strip())<=2000:return jsonify(error="Invalid question"),400
    submit(q)
    return jsonify(status="queued"),202
@app.get("/")
def home():
    return render_template_string("""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>EUREKA Labs</title><style>body{background:#090d14;color:#e5f4f5;font:16px system-ui;max-width:900px;margin:40px auto;padding:20px}h1{letter-spacing:.25em}article{border:1px solid #30434c;padding:16px;margin:12px 0;border-radius:12px;white-space:pre-wrap;overflow-wrap:anywhere}small{color:#7bd6d7}input,textarea,button{display:block;margin:10px 0;padding:12px;width:90%;background:#15232e;color:white;border:1px solid #456}</style><h1>EUREKA</h1><small>DISCOVERY NEVER SLEEPS · RESEARCH PROTOTYPE</small><h2>Research missions</h2><section id=m></section><h2>Submit a theory</h2><textarea id=q placeholder="Research question"></textarea><input id=k type=password placeholder="Submission key"><button onclick="send()">Submit</button><p id=s></p><h2>Research log</h2><section id=e></section><script>function show(id,rows,format){let el=document.getElementById(id);el.replaceChildren();for(let r of rows){let a=document.createElement('article');a.textContent=format(r);el.append(a)}}async function load(){let r=await fetch('/api/research');let d=await r.json();show('m',d.missions,x=>x.status+' · '+x.question);document.querySelectorAll('#m article').forEach((a,i)=>{let l=document.createElement('a');l.href='/api/evidence/'+encodeURIComponent(d.missions[i].id);l.textContent='View reproducible evidence package';l.style.cssText='display:block;color:#7bd6d7;margin-top:12px';a.append(l)});show('e',d.events,x=>x.role+' · '+x.created+'\\n'+x.body)}async function send(){let r=await fetch('/api/theories',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+document.getElementById('k').value},body:JSON.stringify({question:document.getElementById('q').value})});document.getElementById('s').textContent=JSON.stringify(await r.json());load()}load();setInterval(load,15000)</script>""")
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.getenv("PORT","8000")))
