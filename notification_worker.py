"""Run one bounded notification cycle; schedule externally, never on import."""
import logging
import notification_delivery,telegram_delivery
def run():
    result={}
    for name,worker in (("email",notification_delivery),("telegram",telegram_delivery)):
        try:result[name]={"attempted":worker.deliver(limit=20),"ok":True}
        except Exception:
            logging.error("Notification cycle failed for %s",name)
            result[name]={"ok":False}
    return result
if __name__=="__main__":
    import json,os,sys,time
    if "--loop" in sys.argv:
        interval=max(60,min(3600,int(os.getenv("NOTIFICATION_INTERVAL_SECONDS","300"))))
        while True:
            print(json.dumps(run()),flush=True)
            time.sleep(interval)
    result=run()
    print(json.dumps(result))
    raise SystemExit(0 if all(x["ok"] for x in result.values()) else 1)
