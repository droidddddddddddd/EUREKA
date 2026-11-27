"""Explicitly invoked delivery worker; no automatic network calls on import."""
import os,json,time,smtplib,ssl
from datetime import datetime
from email.message import EmailMessage
from engine import connect
from discovery_alerts import inbox
from human_accounts import db,unsubscribe_token
def deliver(limit=20):
    if os.getenv("DISCOVERY_EMAIL_DELIVERY","false").lower()!="true":return 0
    if not all(os.getenv(k) for k in ("SMTP_HOST","SMTP_FROM","SMTP_USERNAME","SMTP_PASSWORD","PUBLIC_BASE_URL","ACCOUNT_SESSION_SECRET")):return 0
    sent=0
    with db() as c:
        c.executescript("CREATE TABLE IF NOT EXISTS member_alert_delivery(user_id TEXT,alert_id TEXT,status TEXT,created INTEGER,PRIMARY KEY(user_id,alert_id));")
        alerts=inbox(c)
        users=[dict(u) for u in c.execute("SELECT * FROM human_users")]
    for u in users:
        prefs=json.loads(u["preferences"])
        if not prefs.get("discovery_email") or not prefs.get("subscribed_at"):continue
        for a in alerts:
            try:
                if datetime.fromisoformat(a["created"]).timestamp()<prefs["subscribed_at"]:continue
            except (ValueError,TypeError):continue
            if sent>=limit:return sent
            with db() as c:
                c.execute("BEGIN IMMEDIATE")
                current=c.execute("SELECT preferences FROM human_users WHERE id=?",(u["id"],)).fetchone()
                if not current or not json.loads(current[0]).get("discovery_email"):break
                if c.execute("SELECT 1 FROM member_alert_delivery WHERE user_id=? AND alert_id=?",(u["id"],a["id"])).fetchone():continue
                c.execute("INSERT INTO member_alert_delivery VALUES(?,?,?,?)",(u["id"],a["id"],"reserved",int(time.time())))
            msg=EmailMessage()
            msg["From"]=os.environ["SMTP_FROM"];msg["To"]=u["email"];msg["Subject"]="EUREKA discovery update"
            base=os.environ["PUBLIC_BASE_URL"].rstrip("/")
            token=unsubscribe_token(u["id"],prefs["subscribed_at"])
            unsub=base+"/account/unsubscribe/"+u["id"]+"/"+str(prefs["subscribed_at"])+"/"+token
            msg["List-Unsubscribe"]="<"+unsub+">"
            msg["List-Unsubscribe-Post"]="List-Unsubscribe=One-Click"
            msg.set_content("A discovery status update has been recorded: "+a["kind"]+". Candidate claims are not verified scientific discoveries. Review the evidence: "+base+"/discoveries\nManage email preferences or unsubscribe: "+base+"/account")
            status="sent"
            try:
                with smtplib.SMTP_SSL(os.environ["SMTP_HOST"],int(os.getenv("SMTP_PORT","465")),timeout=15,context=ssl.create_default_context()) as smtp:
                    smtp.login(os.environ["SMTP_USERNAME"],os.environ["SMTP_PASSWORD"]);smtp.send_message(msg)
            except Exception:status="delivery_uncertain"
            with db() as c:c.execute("UPDATE member_alert_delivery SET status=? WHERE user_id=? AND alert_id=?",(status,u["id"],a["id"]))
            sent+=1
    return sent
if __name__=="__main__":deliver()
