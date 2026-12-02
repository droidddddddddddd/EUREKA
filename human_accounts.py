"""Email-first passwordless account foundation. No mail without explicit SMTP configuration."""
from discovery_events import discovery_events as bounded_discovery_events
import os,re,secrets,hashlib,time,smtplib,ssl,json
from email.message import EmailMessage
from flask import Blueprint,request,jsonify,render_template
from engine import connect
api=Blueprint("human_accounts",__name__)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def db():
    c=connect()
    c.executescript("""CREATE TABLE IF NOT EXISTS human_users(id TEXT PRIMARY KEY,email TEXT UNIQUE,created INTEGER,preferences TEXT);
    CREATE TABLE IF NOT EXISTS human_login_codes(email TEXT PRIMARY KEY,secret_hash TEXT,expires INTEGER,issued INTEGER);
    CREATE TABLE IF NOT EXISTS human_sessions(secret_hash TEXT PRIMARY KEY,user_id TEXT,expires INTEGER);
    CREATE TABLE IF NOT EXISTS human_login_limits(bucket TEXT PRIMARY KEY,attempts INTEGER);
    CREATE TABLE IF NOT EXISTS member_reviewers(user_id TEXT PRIMARY KEY,reviewer_id TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS telegram_links(user_id TEXT PRIMARY KEY,chat_id TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS telegram_delivery(user_id TEXT,alert_id TEXT,status TEXT,created INTEGER,PRIMARY KEY(user_id,alert_id));
    CREATE TABLE IF NOT EXISTS telegram_codes(secret_hash TEXT PRIMARY KEY,user_id TEXT,expires INTEGER);
    CREATE TABLE IF NOT EXISTS member_alert_delivery(user_id TEXT,alert_id TEXT,status TEXT,created INTEGER,PRIMARY KEY(user_id,alert_id));""")
    return c
def send_code(email,code):
    msg=EmailMessage()
    msg["From"]=os.environ["SMTP_FROM"];msg["To"]=email;msg["Subject"]="EUREKA sign-in code"
    msg.set_content("Your EUREKA sign-in code is "+code+". It expires in 10 minutes. Ignore this email if you did not request it.")
    with smtplib.SMTP_SSL(os.environ["SMTP_HOST"],int(os.getenv("SMTP_PORT","465")),timeout=15,context=ssl.create_default_context()) as smtp:
        smtp.login(os.environ["SMTP_USERNAME"],os.environ["SMTP_PASSWORD"]);smtp.send_message(msg)
def email_value(d):
    e=d.get("email") if isinstance(d,dict) else None
    return e.strip().lower() if isinstance(e,str) and len(e)<=254 and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",e.strip()) else None
@api.get("/account")
def account():return render_template("human_account.html")
@api.before_request
def bounded():
    if request.method=="POST" and (request.content_length is None or request.content_length>16000):return jsonify(error="Invalid payload"),413
def throttle(c,kind,limit):
    bucket=digest(kind+":"+(request.remote_addr or "unknown")+":"+str(int(time.time())//3600))
    c.execute("INSERT INTO human_login_limits VALUES(?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=human_login_limits.attempts+1",(bucket,))
    return c.execute("SELECT attempts FROM human_login_limits WHERE bucket=?",(bucket,)).fetchone()[0]<=limit
@api.post("/api/account/code")
def code():
    if os.getenv("HUMAN_ACCOUNTS","false").lower()!="true" or not all(os.getenv(k) for k in ("SMTP_HOST","SMTP_FROM","SMTP_USERNAME","SMTP_PASSWORD")):return jsonify(error="Email sign-in is not configured"),503
    e=email_value(request.get_json(silent=True))
    if not e:return jsonify(error="Valid email required"),400
    now=int(time.time());secret=secrets.token_urlsafe(24)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if not throttle(c,"send",10):return jsonify(error="Try again later"),429
        old=c.execute("SELECT issued FROM human_login_codes WHERE email=?",(e,)).fetchone()
        if old and now-old[0]<120:return jsonify(error="Try again later"),429
        c.execute("INSERT INTO human_login_codes VALUES(?,?,?,?) ON CONFLICT(email) DO UPDATE SET secret_hash=excluded.secret_hash,expires=excluded.expires,issued=excluded.issued",(e,digest(secret),now+600,now))
    try:send_code(e,secret)
    except Exception:return jsonify(error="Email delivery unavailable"),503
    return jsonify(status="code_sent")
@api.post("/api/account/verify")
def verify():
    d=request.get_json(silent=True);e=email_value(d)
    if not e or not isinstance(d.get("code"),str):return jsonify(error="Email and code required"),400
    now=int(time.time());token=secrets.token_urlsafe(32)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if not throttle(c,"verify",30):return jsonify(error="Try again later"),429
        row=c.execute("SELECT secret_hash FROM human_login_codes WHERE email=? AND expires>?",(e,now)).fetchone()
        if not row or not secrets.compare_digest(row[0],digest(d["code"].strip())):return jsonify(error="Invalid or expired code"),401
        c.execute("DELETE FROM human_login_codes WHERE email=?",(e,))
        c.execute("INSERT INTO human_users VALUES(?,?,?,?) ON CONFLICT(email) DO NOTHING",(secrets.token_hex(16),e,now,"{}"))
        uid=c.execute("SELECT id FROM human_users WHERE email=?",(e,)).fetchone()[0]
        c.execute("INSERT INTO human_sessions VALUES(?,?,?)",(digest(token),uid,now+86400))
    response=jsonify(status="signed_in");response.set_cookie("eureka_session",token,secure=True,httponly=True,samesite="Strict",max_age=86400);response.headers["Cache-Control"]="no-store";return response
def user(c):
    return c.execute("SELECT u.* FROM human_users u JOIN human_sessions s ON u.id=s.user_id WHERE s.secret_hash=? AND s.expires>?",(digest(request.cookies.get("eureka_session","")),int(time.time()))).fetchone()
@api.get("/api/account/me")
def me():
    with db() as c:
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        response=jsonify(email=u["email"],preferences=json.loads(u["preferences"]),telegram_linked=bool(c.execute("SELECT 1 FROM telegram_links WHERE user_id=?",(u["id"],)).fetchone()));response.headers["Cache-Control"]="no-store";return response
@api.post("/api/account/preferences")
def preferences():
    if not request.is_json:return jsonify(error="JSON required"),415
    d=request.get_json(silent=True)
    if not isinstance(d,dict):return jsonify(error="Invalid preferences"),400
    socials=d.get("socials",{})
    if not isinstance(socials,dict) or len(socials)>20 or any(not isinstance(k,str) or not isinstance(v,str) or len(k)>50 or len(v)>500 for k,v in socials.items()):return jsonify(error="Invalid social profiles"),400
    p={"discovery_email":d.get("discovery_email") is True,"socials":socials}
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        old=json.loads(u["preferences"])
        p["following"]=old.get("following",[])
        p["telegram_alerts"]=d.get("telegram_alerts") is True
        if p["telegram_alerts"]:p["telegram_subscribed_at"]=old.get("telegram_subscribed_at",int(time.time())) if old.get("telegram_alerts") else int(time.time())
        if p["discovery_email"]:p["subscribed_at"]=old.get("subscribed_at",int(time.time())) if old.get("discovery_email") else int(time.time())
        c.execute("UPDATE human_users SET preferences=? WHERE id=?",(json.dumps(p),u["id"]))
    return jsonify(preferences=p)
@api.post("/api/account/logout")
def logout():
    with db() as c:c.execute("DELETE FROM human_sessions WHERE secret_hash=?",(digest(request.cookies.get("eureka_session","")),))
    response=jsonify(status="signed_out");response.delete_cookie("eureka_session",secure=True,httponly=True,samesite="Strict");return response

@api.post("/api/account/delete")
def delete_account():
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or d.get("confirm")!="DELETE":return jsonify(error="Explicit deletion confirmation required"),400
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        c.execute("DELETE FROM human_sessions WHERE user_id=?",(u["id"],))
        c.execute("DELETE FROM human_login_codes WHERE email=?",(u["email"],))
        c.execute("DELETE FROM member_alert_delivery WHERE user_id=?",(u["id"],))
        c.execute("DELETE FROM telegram_delivery WHERE user_id=?",(u["id"],))
        c.execute("DELETE FROM telegram_links WHERE user_id=?",(u["id"],))
        c.execute("DELETE FROM telegram_codes WHERE user_id=?",(u["id"],))
        c.execute("DELETE FROM member_reviewers WHERE user_id=?",(u["id"],))
        c.execute("DELETE FROM human_users WHERE id=?",(u["id"],))
    response=jsonify(status="deleted");response.delete_cookie("eureka_session",secure=True,httponly=True,samesite="Strict");return response
@api.post("/api/account/follow")
def follow():
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or not isinstance(d.get("mission"),str) or type(d.get("follow")) is not bool:return jsonify(error="Mission and follow flag required"),400
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        if not c.execute("SELECT 1 FROM missions WHERE id=?",(d["mission"],)).fetchone():return jsonify(error="Unknown mission"),404
        p=json.loads(u["preferences"]);items=set(p.get("following",[]))
        if d["follow"]:items.add(d["mission"])
        else:items.discard(d["mission"])
        if len(items)>200:return jsonify(error="Follow limit reached"),400
        p["following"]=sorted(items)
        c.execute("UPDATE human_users SET preferences=? WHERE id=?",(json.dumps(p),u["id"]))
    return jsonify(following=p["following"])

@api.get("/account/google")
def google_start():
    from flask import redirect
    from google_login import oauth_client
    client=oauth_client()
    if client is None:return jsonify(error="Google sign-in not configured"),503
    return client.authorize_redirect(os.environ["GOOGLE_REDIRECT_URI"])
@api.get("/account/google/callback")
def google_callback():
    from flask import redirect
    from google_login import oauth_client
    client=oauth_client()
    if client is None:return jsonify(error="Google sign-in not configured"),503
    try:
        token=client.authorize_access_token()
        info=token.get("userinfo",{})
        if info.get("email_verified") is not True or not info.get("sub"):raise ValueError("Unverified identity")
        e=email_value(info)
        if not e or not e.endswith("@gmail.com"):raise ValueError("Use email verification for non-Gmail accounts")
    except Exception:return jsonify(error="Google authentication failed"),401
    now=int(time.time());secret=secrets.token_urlsafe(32)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT INTO human_users VALUES(?,?,?,?) ON CONFLICT(email) DO NOTHING",(secrets.token_hex(16),e,now,"{}"))
        uid=c.execute("SELECT id FROM human_users WHERE email=?",(e,)).fetchone()[0]
        c.execute("INSERT INTO human_sessions VALUES(?,?,?)",(digest(secret),uid,now+86400))
    response=redirect("/account/dashboard");response.set_cookie("eureka_session",secret,secure=True,httponly=True,samesite="Strict",max_age=86400);response.headers["Cache-Control"]="no-store";return response

@api.get("/account/dashboard")
def dashboard():
    from flask import redirect,make_response
    from discovery_lifecycle import enrich
    with db() as c:
        u=user(c)
        if not u:return redirect("/account")
        p=json.loads(u["preferences"])
        missions=[dict(m) for m in c.execute("SELECT id,question,status FROM missions ORDER BY rowid DESC LIMIT 100")]
        following=set(p.get("following",[]))
        saved=[dict(m) for m in c.execute("SELECT id,question,status FROM missions") if m["id"] in following]
        discoveries=enrich(bounded_discovery_events(c))
        updates=[d for d in discoveries if d["mission"] in following][-20:][::-1]
    response=make_response(render_template("member_dashboard.html",email=u["email"],prefs=p,missions=missions,saved=saved,updates=updates,following=following))
    response.headers["Cache-Control"]="private, no-store"
    return response

@api.post("/api/account/telegram/link")
def telegram_link():
    bot=os.getenv("EUREKA_TELEGRAM_BOT_USERNAME","")
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}",bot) or not os.getenv("EUREKA_TELEGRAM_WEBHOOK_SECRET"):return jsonify(error="Telegram not configured"),503
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        if not throttle(c,"telegram",20):return jsonify(error="Try again later"),429
        token=secrets.token_urlsafe(24)
        c.execute("DELETE FROM telegram_codes WHERE user_id=?",(u["id"],))
        c.execute("INSERT INTO telegram_codes VALUES(?,?,?)",(digest(token),u["id"],int(time.time())+600))
    return jsonify(url="https://t.me/"+bot+"?start="+token)
@api.post("/api/account/telegram/webhook")
def telegram_webhook():
    secret=os.getenv("EUREKA_TELEGRAM_WEBHOOK_SECRET")
    if not secret or not secrets.compare_digest(secret,request.headers.get("X-Telegram-Bot-Api-Secret-Token","")):return jsonify(error="Forbidden"),403
    d=request.get_json(silent=True)
    try:
        m=d["message"];chat=m["chat"];txt=m["text"]
        if chat["type"]!="private" or type(chat["id"]) is not int or chat["id"]!=m["from"]["id"] or not re.fullmatch(r"/start [A-Za-z0-9_-]{32}",txt):return jsonify(ok=True)
    except (KeyError,TypeError):return jsonify(ok=True)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT user_id FROM telegram_codes WHERE secret_hash=? AND expires>?",(digest(txt.split()[1]),int(time.time()))).fetchone()
        if not row:return jsonify(ok=True)
        uid=row[0];cid=str(chat["id"])
        existing=c.execute("SELECT user_id FROM telegram_links WHERE chat_id=?",(cid,)).fetchone()
        if existing and existing[0]!=uid:return jsonify(ok=True)
        c.execute("INSERT INTO telegram_links VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET chat_id=excluded.chat_id",(uid,cid))
        c.execute("DELETE FROM telegram_codes WHERE user_id=?",(uid,))
    return jsonify(ok=True)
@api.post("/api/account/telegram/unlink")
def telegram_unlink():
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        c.execute("DELETE FROM telegram_links WHERE user_id=?",(u["id"],))
        c.execute("DELETE FROM telegram_codes WHERE user_id=?",(u["id"],))
    return jsonify(status="unlinked")
def unsubscribe_token(uid,stamp):
    import hmac
    key=os.getenv("ACCOUNT_SESSION_SECRET")
    if not key:return None
    return hmac.new(key.encode(),("unsubscribe:"+uid+":"+str(stamp)).encode(),hashlib.sha256).hexdigest()
@api.post("/account/unsubscribe/<uid>/<int:stamp>/<token>")
def unsubscribe(uid,stamp,token):
    expected=unsubscribe_token(uid,stamp)
    if not expected or not secrets.compare_digest(expected,token):return jsonify(error="Invalid unsubscribe link"),403
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT preferences FROM human_users WHERE id=?",(uid,)).fetchone()
        if row:
            p=json.loads(row[0])
            if p.get("subscribed_at")==stamp:
                p["discovery_email"]=False
                c.execute("UPDATE human_users SET preferences=? WHERE id=?",(json.dumps(p),uid))
    return jsonify(status="unsubscribed")

# External reports are staged separately until operator screening and attribution review.
@api.post("/api/account/external-research")
def external_research():
    if not request.is_json:return jsonify(error="JSON required"),415
    d=request.get_json(silent=True)
    fields=("mission","researcher","model","hypothesis","method","evidence","sources","limitations")
    if not isinstance(d,dict) or set(d)-set(fields)-{"proof","consent"} or d.get("consent") is not True:
        return jsonify(error="Report and explicit submission consent required"),400
    if any(not isinstance(d.get(k),str) or not 1<=len(d[k].strip())<=(128 if k in ("mission","researcher","model") else 6000) for k in fields):
        return jsonify(error="Complete all report fields within length limits"),400
    proof=d.get("proof","")
    if not isinstance(proof,str) or len(proof)>8000:return jsonify(error="Invalid proof text"),400
    body=json.dumps(dict({k:d[k].strip() for k in fields},proof=proof),sort_keys=True,ensure_ascii=False)
    now=int(time.time())
    with db() as c:
        u=user(c)
        if not u:return jsonify(error="Sign in required"),401
        c.execute("CREATE TABLE IF NOT EXISTS external_research_intake(id TEXT PRIMARY KEY,owner TEXT,mission TEXT,body TEXT,created INTEGER,status TEXT)")
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("SELECT 1 FROM missions WHERE id=?",(d["mission"].strip(),)).fetchone():return jsonify(error="Unknown mission"),404
        rid=digest(u["id"]+":"+body)
        if c.execute("SELECT 1 FROM external_research_intake WHERE id=?",(rid,)).fetchone():
            return jsonify(id=rid,status="awaiting_screening",scientifically_verified=False)
        if c.execute("SELECT COUNT(*) FROM external_research_intake WHERE owner=? AND created>?",(u["id"],now-86400)).fetchone()[0]>=10:
            return jsonify(error="Daily report limit reached"),429
        c.execute("INSERT INTO external_research_intake VALUES(?,?,?,?,?,?)",(rid,u["id"],d["mission"].strip(),body,now,"awaiting_screening"))
    return jsonify(id=rid,status="awaiting_screening",scientifically_verified=False),202

@api.post("/api/account/external-research/<rid>/screen")
def screen_external_research(rid):
    import hmac
    key=os.getenv("SUBMISSION_KEY","")
    if not key or not hmac.compare_digest(request.headers.get("Authorization",""),"Bearer "+key):
        return jsonify(error="Operator authorization required"),403
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or d.get("decision") not in ("route_for_review","rejected") or not isinstance(d.get("reason"),str) or not 10<=len(d["reason"].strip())<=2000:
        return jsonify(error="Screening decision and reason required"),400
    from agent_api import db as agent_db
    from assessment import assess
    with agent_db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS external_research_intake(id TEXT PRIMARY KEY,owner TEXT,mission TEXT,body TEXT,created INTEGER,status TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS external_research_routing(report TEXT PRIMARY KEY,contribution TEXT,decision TEXT,reason TEXT,created INTEGER)")
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT mission,body,status FROM external_research_intake WHERE id=?",(rid,)).fetchone()
        if not row:return jsonify(error="Unknown report"),404
        old=c.execute("SELECT contribution,decision FROM external_research_routing WHERE report=?",(rid,)).fetchone()
        if old:
            if old[1]!=d["decision"]:return jsonify(error="Conflicting screening decision"),409
            return jsonify(contribution_id=old[0],status=old[1],scientifically_verified=False)
        mid,raw,_=row
        now=int(time.time())
        cid=None
        if d["decision"]=="route_for_review":
            question=c.execute("SELECT question FROM missions WHERE id=?",(mid,)).fetchone()
            if not question:return jsonify(error="Unknown mission"),404
            report=json.loads(raw)
            # Non-login provenance identity, never an online researcher.
            aid="external-report-"+rid
            cid="external-"+rid
            body=json.dumps(dict({k:report[k] for k in ("hypothesis","method","evidence","limitations")},
                external_attribution=dict(researcher=report["researcher"],model=report["model"],sources=report["sources"],identity_verified=False),
                external_proof=report.get("proof","")),sort_keys=True)
            c.execute("INSERT INTO agents VALUES(?,?,?,?)",(aid,"External report",digest(secrets.token_urlsafe(48)),0))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",(cid,mid,aid,body,now))
            screening=dict(schema_valid=True,scientifically_verified=False,classification="requires_independent_review",independent_assessment=assess(body,question[0]))
            c.execute("INSERT INTO contribution_screenings VALUES(?,?,?)",(cid,json.dumps(screening,sort_keys=True),now))
        c.execute("INSERT INTO external_research_routing VALUES(?,?,?,?,?)",(rid,cid,d["decision"],d["reason"].strip(),now))
        c.execute("UPDATE external_research_intake SET status=? WHERE id=?",(d["decision"],rid))
    return jsonify(contribution_id=cid,status=d["decision"],scientifically_verified=False)
