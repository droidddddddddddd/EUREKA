"""Opt-in Telegram discovery delivery. Run explicitly from a configured scheduler."""
import os,json,time
from datetime import datetime
from urllib.request import Request,urlopen
from human_accounts import db
from discovery_alerts import inbox
def send(chat,text):
    token=os.environ["EUREKA_TELEGRAM_BOT_TOKEN"]
    req=Request("https://api.telegram.org/bot"+token+"/sendMessage",data=json.dumps({"chat_id":chat,"text":text,"link_preview_options":{"is_disabled":True}}).encode(),headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=15) as response:
        if json.load(response).get("ok") is not True:raise RuntimeError("Delivery rejected")
def deliver(limit=20):
    if os.getenv("DISCOVERY_TELEGRAM_DELIVERY","false").lower()!="true" or not all(os.getenv(k) for k in ("EUREKA_TELEGRAM_BOT_TOKEN","PUBLIC_BASE_URL")):return 0
    with db() as c:
        alerts=inbox(c)
        users=[dict(u) for u in c.execute("SELECT u.id,u.preferences,t.chat_id FROM human_users u JOIN telegram_links t ON t.user_id=u.id")]
    attempts=0
    for u in users:
        for a in alerts:
            if attempts>=limit:return attempts
            with db() as c:
                c.execute("BEGIN IMMEDIATE")
                current=c.execute("SELECT u.preferences,t.chat_id FROM human_users u JOIN telegram_links t ON t.user_id=u.id WHERE u.id=?",(u["id"],)).fetchone()
                if not current or current[1]!=u["chat_id"]:break
                p=json.loads(current[0])
                if not p.get("telegram_alerts") or not p.get("telegram_subscribed_at"):break
                try:
                    if datetime.fromisoformat(a["created"]).timestamp()<p["telegram_subscribed_at"]:continue
                except (ValueError,TypeError):continue
                if c.execute("SELECT 1 FROM telegram_delivery WHERE user_id=? AND alert_id=?",(u["id"],a["id"])).fetchone():continue
                c.execute("INSERT INTO telegram_delivery VALUES(?,?,?,?)",(u["id"],a["id"],"reserved",int(time.time())))
            status="sent"
            try:send(u["chat_id"],"EUREKA discovery update: "+a["kind"]+". Candidate findings are not verified scientific discoveries. Review evidence: "+os.environ["PUBLIC_BASE_URL"].rstrip("/")+"/discoveries")
            except Exception:status="delivery_uncertain"
            with db() as c:c.execute("UPDATE telegram_delivery SET status=? WHERE user_id=? AND alert_id=?",(status,u["id"],a["id"]))
            attempts+=1
    return attempts
if __name__=="__main__":deliver()
