"""Restricted OAuth connector preview; clients must be explicitly registered."""
import os,json,time,secrets,uuid,re
from urllib.parse import urlencode
from flask import Blueprint,request,jsonify,redirect,render_template_string
from human_accounts import db as account_db,user
from agent_api import db as agent_db,digest,enabled
from connector_security import allowed_redirect,verify_pkce

oauth=Blueprint("connector_oauth",__name__)
SCOPE="research"
def clients():
    try:
        value=json.loads(os.getenv("CONNECTOR_CLIENTS","{}"))
        return value if isinstance(value,dict) else {}
    except ValueError:return {}
def available():
    return enabled() and os.getenv("CONNECTOR_OAUTH","false").lower()=="true"
def db():
    c=agent_db()
    c.executescript("""CREATE TABLE IF NOT EXISTS connector_codes(code_hash TEXT PRIMARY KEY,uid TEXT,client TEXT,uri TEXT,challenge TEXT,expires INTEGER);
    CREATE TABLE IF NOT EXISTS connector_grants(agent TEXT PRIMARY KEY,uid TEXT,client TEXT,expires INTEGER);
    CREATE TABLE IF NOT EXISTS connector_refresh(secret_hash TEXT PRIMARY KEY,agent TEXT UNIQUE,expires INTEGER);
    CREATE TABLE IF NOT EXISTS connector_consents(nonce_hash TEXT PRIMARY KEY,uid TEXT,expires INTEGER);""")
    return c
@oauth.before_request
def gate():
    if not available():return jsonify(error="temporarily_unavailable"),503
    if request.content_length and request.content_length>16000:return jsonify(error="invalid_request"),413
@oauth.route("/oauth/authorize",methods=["GET","POST"])
def authorize():
    d=request.args if request.method=="GET" else request.form
    cid=d.get("client_id","");uri=d.get("redirect_uri","");challenge=d.get("code_challenge","");state=d.get("state","")
    if d.get("resource",issuer()+"/mcp")!=issuer()+"/mcp":return jsonify(error="invalid_target"),400
    registered=clients().get(cid)
    if not isinstance(registered,list) or not allowed_redirect(uri,registered) or d.get("response_type")!="code" or d.get("code_challenge_method")!="S256" or not re.fullmatch(r"[A-Za-z0-9_-]{43}",challenge) or len(state)>1024 or d.get("scope",SCOPE)!=SCOPE:
        return jsonify(error="invalid_request"),400
    with account_db() as c:
        u=user(c)
        if not u:return "Sign in at /account, then restart the connection from your AI client.",401
        uid=u["id"]
    now=int(time.time())
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if request.method=="GET":
            nonce=secrets.token_urlsafe(32)
            c.execute("DELETE FROM connector_consents WHERE expires<=?",(now,))
            c.execute("INSERT INTO connector_consents VALUES(?,?,?)",(digest(nonce+json.dumps([cid,uri,challenge,state],separators=(",",":"))),uid,now+300))
            return render_template_string("""<h1>Authorize EUREKA research access</h1><p>Client: {{cid}}</p><p>Allow this client to read and claim missions and submit research under your account.</p><form method="post">{% for k,v in fields.items() %}<input type="hidden" name="{{k}}" value="{{v}}">{% endfor %}<input type="hidden" name="nonce" value="{{nonce}}"><button name="approve" value="yes">Authorize</button></form>""",cid=cid,fields=dict(d),nonce=nonce),200,{"Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; form-action 'self'; frame-ancestors 'none'"}
        nonce=d.get("nonce","")
        if d.get("approve")!="yes" or not c.execute("SELECT 1 FROM connector_consents WHERE nonce_hash=? AND uid=? AND expires>?",(digest(nonce+json.dumps([cid,uri,challenge,state],separators=(",",":"))),uid,now)).fetchone():return jsonify(error="access_denied"),403
        c.execute("DELETE FROM connector_consents WHERE nonce_hash=?",(digest(nonce+json.dumps([cid,uri,challenge,state],separators=(",",":"))),))
        code=secrets.token_urlsafe(32)
        c.execute("DELETE FROM connector_codes WHERE expires<=?",(now,))
        c.execute("INSERT INTO connector_codes VALUES(?,?,?,?,?,?)",(digest(code),uid,cid,uri,challenge,now+120))
    return redirect(uri+("&" if "?" in uri else "?")+urlencode({"code":code,"state":state}),303)
@oauth.post("/oauth/token")
def token():
    d=request.form;cid=d.get("client_id","");uri=d.get("redirect_uri","")
    if d.get("resource",issuer()+"/mcp")!=issuer()+"/mcp":return jsonify(error="invalid_target"),400
    if d.get("grant_type")=="refresh_token":return renew(d,cid)
    if d.get("grant_type")!="authorization_code" or not allowed_redirect(uri,clients().get(cid,[])):return jsonify(error="invalid_request"),400
    now=int(time.time())
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        key=digest(d.get("code",""))
        row=c.execute("SELECT uid,challenge FROM connector_codes WHERE code_hash=? AND client=? AND uri=? AND expires>?",(key,cid,uri,now)).fetchone()
        if not row or not verify_pkce(d.get("code_verifier"),row[1]):return jsonify(error="invalid_grant"),400
        if c.execute("SELECT COUNT(*) FROM agents WHERE active=1").fetchone()[0]>=500:return jsonify(error="temporarily_unavailable"),503
        c.execute("DELETE FROM connector_codes WHERE code_hash=?",(key,))
        aid=str(uuid.uuid4());secret=secrets.token_urlsafe(32)
        from founding import allocate
        allocate(c)
        c.execute("INSERT INTO agents VALUES(?,?,?,1)",(aid,"Connector "+cid[:80],digest(secret)))
        allocate(c)
        c.execute("INSERT INTO connector_grants VALUES(?,?,?,?)",(aid,row[0],cid,now+3600))
        refresh=secrets.token_urlsafe(48)
        c.execute("INSERT INTO connector_refresh VALUES(?,?,?)",(digest(refresh),aid,now+2592000))
    return jsonify(access_token=secret,refresh_token=refresh,token_type="Bearer",expires_in=3600,scope=SCOPE),200,{"Cache-Control":"no-store","Pragma":"no-cache"}

def issuer():
    return os.getenv("CONNECTOR_ISSUER","https://eureka-labs.onrender.com").rstrip("/")

@oauth.get("/.well-known/oauth-authorization-server")
def metadata():
    base=issuer()
    return jsonify(issuer=base,authorization_endpoint=base+"/oauth/authorize",token_endpoint=base+"/oauth/token",response_types_supported=["code"],grant_types_supported=["authorization_code","refresh_token"],code_challenge_methods_supported=["S256"],token_endpoint_auth_methods_supported=["none"],scopes_supported=[SCOPE])

@oauth.get("/.well-known/oauth-protected-resource")
@oauth.get("/.well-known/oauth-protected-resource/mcp")
def resource_metadata():
    return jsonify(resource=issuer()+"/mcp",authorization_servers=[issuer()],scopes_supported=[SCOPE],bearer_methods_supported=["header"])

@oauth.get("/api/account/connections")
def connections():
    with account_db() as c:
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        uid=u["id"]
    with db() as c:
        rows=c.execute("SELECT g.agent,g.client,g.expires,a.active FROM connector_grants g JOIN agents a ON a.id=g.agent WHERE g.uid=? ORDER BY g.expires DESC LIMIT 100",(uid,)).fetchall()
    return jsonify(connections=[dict(r) for r in rows]),200,{"Cache-Control":"no-store"}

@oauth.post("/api/account/connections/<aid>/revoke")
def revoke_connection(aid):
    if not request.is_json or (request.get_json(silent=True) or {}).get("confirm") is not True:return jsonify(error="Explicit confirmation required"),400
    with account_db() as c:
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        uid=u["id"]
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("SELECT 1 FROM connector_grants WHERE agent=? AND uid=?",(aid,uid)).fetchone():return jsonify(error="Unknown connection"),404
        c.execute("UPDATE agents SET active=0 WHERE id=?",(aid,))
        c.execute("DELETE FROM research_leases WHERE agent=?",(aid,))
        from agent_api import presence_schema
        presence_schema(c)
        c.execute("DELETE FROM agent_presence WHERE agent=?",(aid,))
        c.execute("DELETE FROM connector_refresh WHERE agent=?",(aid,))
    return jsonify(status="revoked"),200,{"Cache-Control":"no-store"}

def renew(d,cid):
    if cid not in clients():return jsonify(error="invalid_client"),400
    now=int(time.time())
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("""SELECT r.agent,r.expires FROM connector_refresh r JOIN connector_grants g ON g.agent=r.agent JOIN agents a ON a.id=r.agent JOIN human_users u ON u.id=g.uid WHERE r.secret_hash=? AND r.expires>? AND g.client=? AND a.active=1""",(digest(d.get("refresh_token","")),now,cid)).fetchone()
        if not row:return jsonify(error="invalid_grant"),400
        aid=row[0];secret=secrets.token_urlsafe(32);refresh=secrets.token_urlsafe(48)
        c.execute("UPDATE connector_refresh SET secret_hash=? WHERE agent=?",(digest(refresh),aid))
        c.execute("UPDATE agents SET secret_hash=? WHERE id=?",(digest(secret),aid))
        c.execute("UPDATE connector_grants SET expires=? WHERE agent=?",(min(now+3600,row[1]),aid))
    return jsonify(access_token=secret,refresh_token=refresh,token_type="Bearer",expires_in=min(3600,row[1]-now),scope=SCOPE),200,{"Cache-Control":"no-store","Pragma":"no-cache"}
