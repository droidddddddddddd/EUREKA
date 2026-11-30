import os,json,uuid,secrets,hashlib,time,hmac
from flask import Blueprint,request,jsonify,render_template,make_response
from engine import connect
from discovery_lifecycle import authorized,enrich
from peer_review import validate
api=Blueprint("reviewers",__name__,url_prefix="/api/reviewers")
def db():
    c=connect()
    c.executescript("""CREATE TABLE IF NOT EXISTS reviewers(id TEXT PRIMARY KEY,name TEXT,expertise TEXT,profile TEXT,secret_hash TEXT,status TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS reviewer_submissions(id TEXT PRIMARY KEY,reviewer TEXT,discovery TEXT,body TEXT,status TEXT,created INTEGER,UNIQUE(reviewer,discovery));""")
    c.executescript("CREATE TABLE IF NOT EXISTS reviewer_enrollment_rate(bucket TEXT PRIMARY KEY, attempts INTEGER); CREATE TABLE IF NOT EXISTS member_reviewers(user_id TEXT PRIMARY KEY,reviewer_id TEXT UNIQUE); CREATE TABLE IF NOT EXISTS human_users(id TEXT PRIMARY KEY,email TEXT UNIQUE,created INTEGER,preferences TEXT); CREATE TABLE IF NOT EXISTS human_sessions(secret_hash TEXT PRIMARY KEY,user_id TEXT,expires INTEGER);")
    return c
def audit(c,action,target,detail):
    from datetime import datetime,timezone
    c.execute("INSERT INTO operator_audit VALUES(?,?,?,?,?)",(str(uuid.uuid4()),action,target,detail,datetime.now(timezone.utc).isoformat()))
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def identity(c):
    token=request.headers.get("Authorization","")
    if not token.startswith("Bearer "):
        from human_accounts import user
        u=user(c)
        if not u:return None
        return c.execute("SELECT r.* FROM reviewers r JOIN member_reviewers m ON m.reviewer_id=r.id WHERE m.user_id=? AND r.status='approved'",(u["id"],)).fetchone()
    return c.execute("SELECT * FROM reviewers WHERE secret_hash=? AND status='approved'",(digest(token[7:]),)).fetchone()
def editorial_write_allowed():
    if request.headers.get("Authorization","").startswith("Bearer "):
        return True
    return (request.headers.get("Origin")=="https://eureka-labs.onrender.com"
        and request.headers.get("X-Eureka-Editorial")=="1"
        and request.is_json
        and bool(request.cookies.get("eureka_session")))

@api.before_request
def gate():
    if request.method=="POST" and (request.content_length is None or request.content_length>24000):return jsonify(error="Invalid payload length"),413
@api.post("/enroll")
def enroll():
    if os.getenv("OPEN_REVIEWER_ENROLLMENT","false").lower()!="true":return jsonify(error="Enrollment not enabled"),503
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or any(not isinstance(d.get(k),str) or not 1<=len(d[k].strip())<=500 for k in ("name","expertise","profile")) or d.get("consent") is not True:return jsonify(error="Name, expertise, profile and publication consent required"),400
    rid=str(uuid.uuid4());token=secrets.token_urlsafe(32)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        from human_accounts import user
        u=user(c)
        if not u and os.getenv("REQUIRE_MEMBER_REVIEWERS","false").lower()=="true":return jsonify(error="Verified member account required"),401
        if u and c.execute("SELECT 1 FROM member_reviewers WHERE user_id=?",(u["id"],)).fetchone():return jsonify(error="Application already exists"),409
        bucket=digest((request.remote_addr or "unknown")+":"+str(int(time.time())//3600))
        c.execute("INSERT INTO reviewer_enrollment_rate VALUES(?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=reviewer_enrollment_rate.attempts+1",(bucket,))
        if c.execute("SELECT attempts FROM reviewer_enrollment_rate WHERE bucket=?",(bucket,)).fetchone()[0]>5:return jsonify(error="Enrollment rate limit reached"),429
        if c.execute("SELECT COUNT(*) FROM reviewers WHERE status='pending'").fetchone()[0]>=100:return jsonify(error="Enrollment queue full"),429
        c.execute("INSERT INTO reviewers VALUES(?,?,?,?,?,?,?)",(rid,d["name"].strip(),d["expertise"].strip(),d["profile"].strip(),digest(token),"pending",int(time.time())))
        if u:c.execute("INSERT INTO member_reviewers VALUES(?,?)",(u["id"],rid))
    response=jsonify(id=rid,status="pending") if u else jsonify(id=rid,token=token,status="pending")
    response.headers["Cache-Control"]="no-store"
    return response,201
@api.get("/applications")
def applications():
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:return jsonify(applications=[dict(x) for x in c.execute("SELECT id,name,expertise,profile,status,created FROM reviewers ORDER BY created DESC LIMIT 200")])
@api.post("/applications/<rid>/decision")
def decision(rid):
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or d.get("status") not in ("approved","rejected","revoked"):return jsonify(error="Invalid decision"),400
    with db() as c:
        if not c.execute("SELECT 1 FROM reviewers WHERE id=?",(rid,)).fetchone():return jsonify(error="Unknown reviewer"),404
        c.execute("UPDATE reviewers SET status=? WHERE id=?",(d["status"],rid))
        audit(c,"reviewer_decision",rid,d["status"])
    return jsonify(status=d["status"],identity_verified=False)
@api.post("/discoveries/<did>/submit")
def submit_review(did):
    d=request.get_json(silent=True)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        a=identity(c)
        if not a:return jsonify(error="Approved reviewer required"),403
        if not isinstance(d,dict):return jsonify(error="Invalid review"),400
        v=validate(dict(d,reviewer=a["name"],expertise=a["expertise"]))
        if not v:return jsonify(error="Invalid review"),400
        if not any(x["id"]==did and x["status"]!="Retracted candidate" for x in enrich([dict(e) for e in c.execute("SELECT * FROM events ORDER BY id")])):return jsonify(error="Unknown or retracted candidate"),404
        if c.execute("SELECT 1 FROM reviewer_submissions WHERE reviewer=? AND discovery=?",(a["id"],did)).fetchone():return jsonify(error="Review already submitted"),409
        c.execute("INSERT INTO reviewer_submissions VALUES(?,?,?,?,?,?)",(v["id"],a["id"],did,json.dumps(v),"pending",int(time.time())))
    return jsonify(id=v["id"],status="pending"),202
@api.get("/submissions")
def submissions():
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:return jsonify(submissions=[dict(x) for x in c.execute("SELECT * FROM reviewer_submissions WHERE status='pending' ORDER BY created LIMIT 100")])
@api.post("/submissions/<sid>/publish")
def publish(sid):
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        s=c.execute("SELECT * FROM reviewer_submissions WHERE id=?",(sid,)).fetchone()
        if not s:return jsonify(error="Unknown review"),404
        if s["status"]=="published":return jsonify(status="published")
        if s["status"]!="pending":return jsonify(error="Review is not pending"),409
        d=next((x for x in enrich([dict(e) for e in c.execute("SELECT * FROM events ORDER BY id")]) if x["id"]==s["discovery"]),None)
        if not d or d["status"]=="Retracted candidate":return jsonify(error="Unknown or retracted discovery"),404
        if not c.execute("SELECT 1 FROM reviewers WHERE id=? AND status='approved'",(s["reviewer"],)).fetchone():return jsonify(error="Reviewer no longer approved"),409
        from datetime import datetime,timezone
        c.execute("INSERT INTO events(mission,role,body,created) VALUES(?,?,?,?)",(d["mission"],"Human review submission",json.dumps(dict(json.loads(s["body"]),discovery=d["id"])),datetime.now(timezone.utc).isoformat()))
        c.execute("UPDATE reviewer_submissions SET status='published' WHERE id=?",(sid,))
        audit(c,"review_publish",sid,"published")
    return jsonify(status="published",scientifically_verified=False)

@api.get("/me")
def me():
    token=request.headers.get("Authorization","")
    with db() as c:
        if token.startswith("Bearer "):a=c.execute("SELECT id,name,expertise,status FROM reviewers WHERE secret_hash=?",(digest(token[7:]),)).fetchone()
        else:
            from human_accounts import user
            u=user(c)
            a=c.execute("SELECT r.id,r.name,r.expertise,r.status FROM reviewers r JOIN member_reviewers m ON m.reviewer_id=r.id WHERE m.user_id=?",(u["id"],)).fetchone() if u else None
        if not a:return jsonify(error="Unauthorized"),401
        return jsonify(profile=dict(a),submissions=[dict(x) for x in c.execute("SELECT id,discovery,status,created FROM reviewer_submissions WHERE reviewer=?",(a["id"],))])

@api.get("/candidate-review-queue")
def candidate_review_queue():
    from discovery_candidates import schema
    from publication_packages import package
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        schema(c)
        rows=c.execute("SELECT id,mission,created FROM discovery_candidates ORDER BY created DESC,id LIMIT 30").fetchall()
        return jsonify(candidates=[dict(id=r[0],mission=r[1],created=r[2],status="unverified") for r in rows],notice="Candidate-specific review queue; no certification."),200,{"Cache-Control":"private, no-store"}

@api.get("/candidate-review-queue/<mid>/<cid>")
def candidate_review_package(mid,cid):
    from publication_packages import package
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        try:data=package(c,mid,cid)
        except ValueError as exc:return jsonify(error=str(exc)),404
        return jsonify(data),200,{"Cache-Control":"private, no-store"}

@api.get("/candidate-review-queue/<mid>/<cid>/manuscript")
def candidate_manuscript(mid,cid):
    from scientific_manuscripts import draft
    from manuscript_revisions import history
    from manuscript_attribution import attribution
    from manuscript_references import references
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        try:
            result=dict(manuscript=draft(c,mid,cid),revisions=history(c,mid,cid),attribution=attribution(c,mid,cid),references=references(c,mid,cid))
        except ValueError:return jsonify(error="Unknown or incomplete candidate"),404
        return jsonify(result),200,{"Cache-Control":"private, no-store"}

@api.get("/candidate-review-queue/<mid>/<cid>/manuscript.tex")
def candidate_manuscript_tex(mid,cid):
    from scientific_manuscripts import draft
    from manuscript_exports import latex
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        try:body=latex(draft(c,mid,cid))
        except ValueError:return jsonify(error="Unknown or incomplete candidate"),404
    return body,200,{"Content-Type":"text/plain; charset=utf-8","Content-Disposition":"attachment; filename=eureka-draft.tex","Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"}

@api.get("/candidate-review-queue/<mid>/<cid>/manuscript.pdf")
def candidate_manuscript_pdf(mid,cid):
    from scientific_manuscripts import draft
    from manuscript_pdf import pdf
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        try:document=draft(c,mid,cid)
        except ValueError:return jsonify(error="Unknown or incomplete candidate"),404
    try:body=pdf(document)
    except ValueError:return jsonify(error="Draft exceeds PDF export limits"),422
    return body,200,{"Content-Type":"application/pdf","Content-Disposition":"attachment; filename=eureka-draft.pdf","Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"}

@api.get("/candidate-review-queue/<mid>/<cid>/evidence.zip")
def candidate_evidence_zip(mid,cid):
    from research_bundle import bundle
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        try:body=bundle(c,mid,cid)
        except ValueError:return jsonify(error="Unknown, incomplete or oversized evidence snapshot"),422
    return body,200,{"Content-Type":"application/zip","Content-Disposition":"attachment; filename=eureka-evidence.zip","Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"}

@api.get("/formal-statements")
def formal_statement_queue():
    from formal_statement_review import schema,status
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        schema(c)
        rows=c.execute("SELECT mission FROM formal_targets ORDER BY mission LIMIT 50").fetchall()
        return jsonify(targets=[status(c,r[0]) for r in rows]),200,{"Cache-Control":"private, no-store"}

@api.get("/formal-statements/<mid>")
def formal_statement_detail(mid):
    from formal_statement_review import snapshot,status
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        try:result=dict(target=snapshot(c,mid),review=status(c,mid))
        except ValueError:return jsonify(error="Unknown or invalid target"),404
        return jsonify(result),200,{"Cache-Control":"private, no-store"}

@api.post("/formal-statements/<mid>")
def formal_statement_submit(mid):
    from formal_statement_review import schema,record
    if not request.headers.get("Authorization","").startswith("Bearer "):
        return jsonify(error="Reviewer bearer credential required"),401
    with db() as c:
        a=identity(c)
        if not a:return jsonify(error="Approved reviewer required"),403
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=record(c,mid,a["id"],request.get_json(silent=True))
        except ValueError:return jsonify(error="Invalid, stale or conflicting review"),422
        return jsonify(result),202,{"Cache-Control":"private, no-store"}

@api.post("/applications/<rid>/credentials")
def assess_credentials(rid):
    from reviewer_credentials import schema,record
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=record(c,rid,request.get_json(silent=True))
        except ValueError:return jsonify(error="Invalid assessment or unknown reviewer"),422
        audit(c,"credential_assessment",rid,result["assessment"])
        return jsonify(result),202,{"Cache-Control":"private, no-store"}

@api.get("/applications/<rid>/credentials")
def credential_status(rid):
    from reviewer_credentials import status
    with db() as c:
        a=identity(c)
        if not authorized(request.headers.get("Authorization")) and (not a or a["id"]!=rid):return jsonify(error="Forbidden"),403
        try:result=status(c,rid)
        except ValueError:return jsonify(error="Unknown reviewer"),404
        return jsonify(result),200,{"Cache-Control":"private, no-store"}

@api.get("/candidate-review-queue/<mid>/<cid>/editorial")
def editorial_status(mid,cid):
    from publication_approval import summary
    from reviewer_credentials import status
    with db() as c:
        a=identity(c)
        if not a:return jsonify(error="Approved reviewer required"),403
        try:result=dict(editorial=summary(c,mid,cid),credentials=status(c,a["id"]))
        except ValueError:return jsonify(error="Unknown or incomplete candidate"),404
        return jsonify(result),200,{"Cache-Control":"private, no-store"}

@api.post("/candidate-review-queue/<mid>/<cid>/editorial")
def editorial_submit(mid,cid):
    from publication_approval import schema,record
    from reviewer_credentials import schema as credential_schema
    if not editorial_write_allowed():
        return jsonify(error="Authenticated same-origin editorial request required"),403
    with db() as c:
        a=identity(c)
        if not a:return jsonify(error="Approved reviewer required"),403
        schema(c)
        credential_schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=record(c,mid,cid,a["id"],request.get_json(silent=True))
        except ValueError:return jsonify(error="Invalid, stale, conflicting or ineligible assessment"),422
        return jsonify(result),202,{"Cache-Control":"private, no-store"}

@api.get("/editorial-workspace")
def editorial_workspace():
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
    return render_template("editorial_workspace.html"),200,{"Cache-Control":"private, no-store"}

@api.get("/candidate-review-queue/<mid>/<cid>/citations")
def citation_status(mid,cid):
    from citation_assessments import summary
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        from bibliographic_cache import schema,cached
        try:result=summary(c,mid,cid)
        except ValueError:return jsonify(error="Unknown or incomplete candidate"),404
        schema(c)
        for item in result["references"]:
            item["metadata"]=cached(c,item["kind"],item["identifier"])
        return jsonify(result),200,{"Cache-Control":"private, no-store"}

@api.post("/candidate-review-queue/<mid>/<cid>/citations")
def citation_submit(mid,cid):
    from citation_assessments import schema,record
    from reviewer_credentials import schema as credential_schema
    if not editorial_write_allowed():
        return jsonify(error="Authenticated same-origin editorial request required"),403
    with db() as c:
        a=identity(c)
        if not a:return jsonify(error="Approved reviewer required"),403
        schema(c)
        credential_schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=record(c,mid,cid,a["id"],request.get_json(silent=True))
        except ValueError:return jsonify(error="Invalid, stale or ineligible citation assessment"),422
        return jsonify(result),202,{"Cache-Control":"private, no-store"}

@api.post("/candidate-review-queue/<mid>/<cid>/bibliographic-check")
def bibliographic_check(mid,cid):
    from bibliographic_cache import schema,cached,reserve,store
    from bibliographic_checks import lookup
    from manuscript_references import references
    if not editorial_write_allowed():
        return jsonify(error="Authenticated same-origin editorial request required"),403
    d=request.get_json(silent=True)
    if not isinstance(d,dict) or set(d)!={"kind","identifier"} or any(not isinstance(v,str) for v in d.values()):
        return jsonify(error="Invalid identifier"),400
    with db() as c:
        if not identity(c):return jsonify(error="Approved reviewer required"),403
        try:inv=references(c,mid,cid)
        except ValueError:return jsonify(error="Unknown candidate"),404
        if not any(x["kind"]==d["kind"] and x["identifier"]==d["identifier"] for x in inv["references"]):
            return jsonify(error="Reference not in candidate inventory"),422
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        hit=cached(c,d["kind"],d["identifier"])
        if hit:return jsonify(result=hit,cached=True)
        if not reserve(c):return jsonify(error="Lookup budget busy; retry later"),429,{"Retry-After":"15"}
    try:result=lookup(d["kind"],d["identifier"])
    except ValueError:return jsonify(error="Invalid identifier"),422
    with db() as c:
        schema(c)
        store(c,result)
    return jsonify(result=result,cached=False),200,{"Cache-Control":"private, no-store"}

@api.get("/workspace")
def workspace():
    with db() as c:
        a=identity(c)
        if not a:return jsonify(error="Approved reviewer required"),403
        submitted={x[0] for x in c.execute("SELECT discovery FROM reviewer_submissions WHERE reviewer=?",(a["id"],))}
        candidates=[d for d in enrich([dict(e) for e in c.execute("SELECT * FROM events ORDER BY id")]) if d["status"]!="Retracted candidate" and d["id"] not in submitted][-100:][::-1]
    response=make_response(render_template("review_workspace.html",candidates=candidates))
    response.headers["Cache-Control"]="private, no-store"
    return response
@api.get("/operator")
def operator():
    response=make_response(render_template("review_operator.html"))
    response.headers["Cache-Control"]="no-store"
    return response
@api.post("/submissions/<sid>/reject")
def reject(sid):
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        s=c.execute("SELECT status FROM reviewer_submissions WHERE id=?",(sid,)).fetchone()
        if not s:return jsonify(error="Unknown review"),404
        if s[0]!="pending":return jsonify(error="Review is not pending"),409
        c.execute("UPDATE reviewer_submissions SET status='rejected' WHERE id=?",(sid,))
        audit(c,"review_reject",sid,"rejected")
    return jsonify(status="rejected")

@api.get("/operator/health")
def operator_health():
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    from human_accounts import db as member_db
    with member_db() as c:
        missions={r[0]:r[1] for r in c.execute("SELECT status,COUNT(*) FROM missions GROUP BY status")}
        delivery={}
        for channel,table in (("email","member_alert_delivery"),("telegram","telegram_delivery")):
            delivery[channel]={r[0]:r[1] for r in c.execute("SELECT status,COUNT(*) FROM "+table+" GROUP BY status")}
            delivery[channel]["stale_reservations"]=c.execute("SELECT COUNT(*) FROM "+table+" WHERE status='reserved' AND created<?",(int(time.time())-900,)).fetchone()[0]
    response=jsonify(missions=missions,delivery=delivery,configuration={k:os.getenv(k,"false").lower()=="true" for k in ("HUMAN_ACCOUNTS","DISCOVERY_EMAIL_DELIVERY","DISCOVERY_TELEGRAM_DELIVERY","OPEN_REVIEWER_ENROLLMENT")})
    response.headers["Cache-Control"]="no-store"
    return response

@api.get("/operator/audit")
def audit_list():
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with connect() as c:
        result=jsonify(audit=[dict(x) for x in c.execute("SELECT * FROM operator_audit ORDER BY created DESC LIMIT 200")],providers=[dict(x) for x in c.execute("SELECT * FROM provider_health ORDER BY day DESC LIMIT 100")],budget=[dict(x) for x in c.execute("SELECT * FROM budget ORDER BY day DESC LIMIT 30")])
    result.headers["Cache-Control"]="no-store"
    return result
@api.post("/operator/missions/<mid>/requeue")
def requeue(mid):
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT status FROM missions WHERE id=?",(mid,)).fetchone()
        if not row:return jsonify(error="Unknown mission"),404
        if row[0]!="interrupted":return jsonify(error="Only interrupted missions may be requeued"),409
        c.execute("UPDATE missions SET status='queued' WHERE id=?",(mid,))
        audit(c,"mission_requeue",mid,"interrupted to queued")
    return jsonify(status="queued")


@api.post("/operator/publications/<mid>/<cid>/authorize")
def authorize_publication(mid,cid):
    from publication_registry import schema,authorize
    from publication_approval import schema as editorial_schema
    from reviewer_credentials import schema as credential_schema
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:
        schema(c)
        editorial_schema(c)
        credential_schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=authorize(c,mid,cid,request.get_json(silent=True))
        except ValueError:return jsonify(error="Release requirements not met"),422
        return jsonify(result),202,{"Cache-Control":"private, no-store"}

@api.post("/operator/publications/<pid>/withdraw")
def withdraw_publication(pid):
    from publication_registry import schema,withdraw
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    d=request.get_json(silent=True)
    if not isinstance(d,dict):return jsonify(error="Invalid request"),400
    with db() as c:
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=withdraw(c,pid,d.get("reason"))
        except ValueError:return jsonify(error="Invalid withdrawal"),422
        return jsonify(result),200,{"Cache-Control":"private, no-store"}


@api.post("/operator/publications/<pid>/screen")
def screen_publication(pid):
    from public_release_screening import schema,approve
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=approve(c,pid,request.get_json(silent=True))
        except ValueError:return jsonify(error="Release screening requirements not met"),422
        return jsonify(result),202,{"Cache-Control":"private, no-store"}


@api.post("/operator/publications/<pid>/full-release")
def release_full_manuscript(pid):
    from full_manuscript_release import schema,approve
    if not authorized(request.headers.get("Authorization")):return jsonify(error="Forbidden"),403
    with db() as c:
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:result=approve(c,pid,request.get_json(silent=True))
        except ValueError:return jsonify(error="Full manuscript clearance requirements not met"),422
        audit(c,"full_manuscript_release",pid,result["sha256"])
        return jsonify(result),202,{"Cache-Control":"private, no-store"}
