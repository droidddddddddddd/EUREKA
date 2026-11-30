"""Fetch only indexed source files from the pinned upstream snapshot."""
import re
from urllib.parse import quote
from urllib.request import build_opener, HTTPRedirectHandler, Request
from external_proof_index import inventory
from external_proof_integrity import MAX_BYTES, inspect

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def source_url(revision,path):
    snapshot,rows=inventory()
    if not isinstance(revision,str) or not re.fullmatch(r"[0-9a-f]{40}",revision) or revision!=snapshot["revision"]:
        raise ValueError("Unpinned revision")
    if not isinstance(path,str) or path not in rows or not path.startswith("proofs/") or any(p in ("",".","..") for p in path.split("/")):
        raise ValueError("Unindexed source")
    if rows[path]["bytes"]>MAX_BYTES:
        raise ValueError("Oversized indexed source")
    return "https://raw.githubusercontent.com/lefttosolve2/open-math-agents/"+revision+"/"+quote(path,safe="/")

def fetch_source(revision,path):
    url=source_url(revision,path)
    opener=build_opener(NoRedirect())
    with opener.open(Request(url,headers={"Accept-Encoding":"identity","User-Agent":"EUREKA-source-integrity"}),timeout=15) as response:
        data=response.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError("Oversized response")
    inspect(path,data)
    return data
