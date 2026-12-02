"""Explicit opt-in paper metadata retrieval; no full-text downloads."""
import os,json,urllib.request,urllib.parse

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def discover(query,limit=10):
    if os.environ.get("CONTINUOUS_RESEARCH_ENABLED")!="1":raise ValueError("Continuous research disabled")
    if not isinstance(query,str) or not 1<=len(query.strip())<=200 or any(ord(ch)<32 for ch in query):raise ValueError("Invalid public search query")
    if type(limit) is not int or not 1<=limit<=20:raise ValueError("Invalid limit")
    url="https://api.crossref.org/works?"+urllib.parse.urlencode({"query.bibliographic":query,"rows":limit,"select":"DOI,title,URL,published,type,relation,update-to"})
    req=urllib.request.Request(url,headers={"User-Agent":"EUREKA-Labs/1.0 (https://eureka-labs.onrender.com)","Accept":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=10) as response:
        raw=response.read(524289)
    if len(raw)>524288:raise ValueError("Metadata response too large")
    return normalize(json.loads(raw),limit)

def normalize(payload,limit=10):
    results=[]
    for item in payload["message"]["items"][:limit]:
        doi=item.get("DOI","")
        titles=item.get("title",[])
        if not isinstance(doi,str) or not doi.lower().startswith("10.") or len(doi)>500 or not isinstance(titles,list) or not titles or not isinstance(titles[0],str):continue
        results.append(dict(source="crossref",external_id=doi.lower(),title=titles[0][:1000],url="https://doi.org/"+urllib.parse.quote(doi,safe="/"),published=item.get("published"),kind=item.get("type"),correction_metadata_present=bool(item.get("relation") or item.get("update-to")),verification="external_unverified"))
    return results
