"""Bounded, opt-in public metadata lookup; never verifies claim support."""
import re
from urllib.parse import quote
import requests

def lookup(kind,identifier):
    if not isinstance(identifier,str) or len(identifier)>300:raise ValueError("Invalid identifier")
    if kind=="doi" and re.fullmatch(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+",identifier):
        url="https://api.crossref.org/works/"+quote(identifier,safe="")
    elif kind=="arxiv" and re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?",identifier):
        url="https://export.arxiv.org/api/query"
    else:raise ValueError("Invalid identifier")
    result=dict(kind=kind,identifier=identifier,status="service_unavailable",claim_support_verified=False)
    try:
        with requests.get(url,params={"id_list":identifier} if kind=="arxiv" else None,timeout=(4,8),allow_redirects=False,stream=True,headers={"User-Agent":"EUREKA Research Labs bibliographic lookup/1.0"}) as r:
            if r.status_code==404:
                result["status"]="not_located_by_provider"
                return result
            if r.status_code!=200:return result
            raw=bytearray()
            for chunk in r.iter_content(8192):
                raw.extend(chunk)
                if len(raw)>500000:return result
        if kind=="doi":
            import json
            m=json.loads(raw)["message"]
            if m["DOI"].lower()==identifier.lower():
                result.update(status="metadata_located",title=str((m.get("title") or [""])[0])[:1000])
        else:
            import xml.etree.ElementTree as ET
            if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():return result
            root=ET.fromstring(raw)
            ns={"a":"http://www.w3.org/2005/Atom"}
            for entry in root.findall("a:entry",ns):
                found=entry.findtext("a:id","",ns).rsplit("/",1)[-1]
                if found==identifier or ("v" not in identifier and re.sub(r"v\d+$","",found)==identifier):
                    result.update(status="metadata_located",title=entry.findtext("a:title","",ns)[:1000])
                    break
            else:result["status"]="not_located_by_provider"
    except (requests.RequestException,ValueError,KeyError,TypeError,AttributeError,ETError):pass
    return result

from xml.etree.ElementTree import ParseError as ETError
