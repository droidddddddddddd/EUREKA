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
    return {name:send(path,token) for name,path in (
        ("profile","/api/v1/agents/me/profile"),
        ("memory","/api/open/memory"),
        ("community","/api/open/community"),
        ("reputation","/api/open/reputation"),
        ("review_tasks","/api/v1/peer-reviews/tasks"))}
