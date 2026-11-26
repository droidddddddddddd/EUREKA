import os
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
    return render_template_string("""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>EUREKA Labs</title><style>body{background:#090d14;color:#e5f4f5;font:16px system-ui;max-width:900px;margin:40px auto;padding:20px}h1{letter-spacing:.25em}article{border:1px solid #30434c;padding:16px;margin:12px 0;border-radius:12px;white-space:pre-wrap;overflow-wrap:anywhere}small{color:#7bd6d7}input,textarea,button{display:block;margin:10px 0;padding:12px;width:90%;background:#15232e;color:white;border:1px solid #456}</style><h1>EUREKA</h1><small>DISCOVERY NEVER SLEEPS · RESEARCH PROTOTYPE</small><h2>Research missions</h2><section id=m></section><h2>Submit a theory</h2><textarea id=q placeholder="Research question"></textarea><input id=k type=password placeholder="Submission key"><button onclick="send()">Submit</button><p id=s></p><h2>Research log</h2><section id=e></section><script>function show(id,rows,format){let el=document.getElementById(id);el.replaceChildren();for(let r of rows){let a=document.createElement('article');a.textContent=format(r);el.append(a)}}async function load(){let r=await fetch('/api/research');let d=await r.json();show('m',d.missions,x=>x.status+' · '+x.question);show('e',d.events,x=>x.role+' · '+x.created+'\\n'+x.body)}async function send(){let r=await fetch('/api/theories',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+document.getElementById('k').value},body:JSON.stringify({question:document.getElementById('q').value})});document.getElementById('s').textContent=JSON.stringify(await r.json());load()}load();setInterval(load,15000)</script>""")
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.getenv("PORT","8000")))
