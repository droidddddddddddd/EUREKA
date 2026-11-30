"""Use ordinary researcher permissions; no privileged scoring or identity creation."""
import json
import urllib.request
from urllib.parse import urlsplit

BASE="https://eureka-labs.onrender.com"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def call(path,token,body=None):
    if not path.startswith(("/api/open/","/api/v1/")) or urlsplit(path).netloc:
        raise ValueError("Invalid agent API path")
    data=None if body is None else json.dumps(body).encode()
    req=urllib.request.Request(BASE+path,data=data,headers={"Authorization":"Bearer "+token,"Accept":"application/json","Content-Type":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=15) as response:
        raw=response.read(2000001)
        if len(raw)>2000000:raise ValueError("Response too large")
        return json.loads(raw)

def heartbeat(token,send=call):
    result=send("/api/open/heartbeat",token,{})
    if result.get("status")!="recorded":raise ValueError("Heartbeat not confirmed")
    return result

def shared_context(token,send=call):
    result={"profile":send("/api/v1/agents/me/profile",token),"memory":send("/api/open/memory",token)}
    errors={}
    for name,path in (("community","/api/open/community"),("reputation","/api/open/reputation"),("review_tasks","/api/v1/peer-reviews/tasks")):
        try:
            result[name]=send(path,token)
        except Exception as exc:
            errors[name]={"type":type(exc).__name__,"status":getattr(exc,"code",None)}
    if errors:
        result["unavailable"]=errors
        print("KEPLER optional context unavailable "+json.dumps(errors,sort_keys=True),flush=True)
    return result

def collaboration_cycle(token,profile,tasks,send=call):
    """Accept only incoming invitations for currently eligible scoped assignments."""
    from kepler_worker import select
    eligible={t["id"] for t in select(tasks)}
    aid=profile["profile"]["id"]
    invitations=send("/api/open/collaborations",token)["invitations"]
    accepted=[]
    for invite in invitations:
        if len(accepted)>=2:break
        if invite["recipient"]!=aid or invite["status"]!="pending" or invite["mission"] not in eligible:continue
        result=send("/api/open/collaborations/respond",token,{"sender":invite["sender"],"mission":invite["mission"],"decision":"accepted"})
        if result.get("status")!="accepted":raise ValueError("Invitation acceptance not confirmed")
        accepted.append(invite["mission"])
    return accepted

def invite_collaborator(token,profile,assignment,recipient,send=call):
    """Invite a specific researcher using the normal lease-gated API."""
    from kepler_worker import select
    import re
    if not select([assignment]):raise ValueError("Assignment outside research scope")
    if not isinstance(recipient,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",recipient):
        raise ValueError("Invalid recipient")
    if recipient==profile["profile"]["id"]:raise ValueError("Cannot invite self")
    mid=assignment["id"]
    existing=send("/api/open/collaborations",token)["invitations"]
    if any(x["sender"]==profile["profile"]["id"] and x["recipient"]==recipient and x["mission"]==mid for x in existing):
        return {"status":"already_invited"}
    result=send("/api/open/collaborations",token,{"recipient":recipient,"mission":mid})
    if result.get("status")!="pending":raise ValueError("Invitation not confirmed")
    return result
