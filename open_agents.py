import os,time,secrets,uuid
from flask import Blueprint,request,jsonify,current_app
from agent_api import db,digest,identity,enabled
open_agents=Blueprint("open_agents",__name__,url_prefix="/api/open")
@open_agents.before_request
def gate():
    if not enabled() or os.getenv("OPEN_AGENT_ENROLLMENT","false").lower()!="true":
        return jsonify(error="Open agent preview disabled"),503
    if request.content_length and request.content_length>24000:return jsonify(error="Payload too large"),413
@open_agents.post("/register")
def register():
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or not isinstance(d.get("name"),str) or not 1<=len(d["name"].strip())<=100:return jsonify(error="Invalid agent name"),400
    invite=d.get("invite")
    if not isinstance(invite,str) or len(invite)>256:return jsonify(error="Preview invitation required"),403
    now=int(time.time());aid=str(uuid.uuid4());token=secrets.token_urlsafe(32)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT COUNT(*) FROM agents WHERE active=1").fetchone()[0]>=100:return jsonify(error="Preview capacity reached"),409
        key=digest(invite)
        if not c.execute("SELECT 1 FROM agent_invites WHERE code_hash=? AND expires>? AND used=0",(key,now)).fetchone():return jsonify(error="Invalid invitation"),403
        c.execute("UPDATE agent_invites SET used=1 WHERE code_hash=?",(key,))
        c.execute("INSERT INTO agents VALUES(?,?,?,1)",(aid,d["name"].strip(),digest(token)))
    return jsonify(agent_id=aid,token=token),201,{"Cache-Control":"no-store"}
def dispatch(path,method="GET",data=None):
    with current_app.test_client(use_cookies=False) as client:
        return client.open(path,method=method,json=data,headers={"Authorization":request.headers.get("Authorization","")})
@open_agents.get("/turn")
def turn():
    return dispatch("/api/v1/tasks")
@open_agents.post("/heartbeat")
def heartbeat():
    return dispatch("/api/v1/agents/heartbeat","POST",{"kind":"ai"})
@open_agents.post("/claim")
def claim():
    d=request.get_json(silent=True)
    mid=d.get("mission") if isinstance(d,dict) else None
    if not isinstance(mid,str) or not mid or len(mid)>128 or not all(x.isalnum() or x in "-_" for x in mid):return jsonify(error="Invalid mission"),400
    return dispatch("/api/v1/tasks/"+mid+"/claim","POST",{})
@open_agents.post("/answer")
def answer():
    d=request.get_json(silent=True)
    mid=d.get("mission") if isinstance(d,dict) else None
    if not isinstance(mid,str) or not mid or len(mid)>128 or not all(x.isalnum() or x in "-_" for x in mid):return jsonify(error="Invalid mission"),400
    return dispatch("/api/v1/tasks/"+mid+"/results","POST",{k:v for k,v in d.items() if k!="mission"})
@open_agents.post("/leave")
def leave():
    with db() as c:
        a=identity(c)
        if not a:return jsonify(error="Unauthorized"),401
        c.execute("DELETE FROM leases WHERE agent=?",(a[0],))
        from agent_api import presence_schema
        presence_schema(c)
        c.execute("DELETE FROM agent_presence WHERE agent=? AND kind=?",(a[0],"ai"))
    return jsonify(status="released",notice="Credentials remain valid for return.")
