"""Read public repository HEAD metadata only; never clone or execute upstream code."""
import os,json,re,urllib.request
from continuous_paper_discovery import NoRedirect
from continuous_research_sources import source

def normalize(source_id,payload):
    s=source(source_id)
    if s["kind"]!="repository_metadata":raise ValueError("Not a repository source")
    revision=payload.get("sha","")
    if not isinstance(revision,str) or not re.fullmatch(r"[0-9a-f]{40}",revision):raise ValueError("Invalid revision")
    return dict(source=source_id,external_id=source_id,revision=revision,verification="external_unverified",content_imported=False)

def poll(source_id):
    if os.environ.get("CONTINUOUS_RESEARCH_ENABLED")!="1":raise ValueError("Continuous research disabled")
    s=source(source_id)
    if s["kind"]!="repository_metadata":raise ValueError("Not a repository source")
    req=urllib.request.Request(s["url"]+"/commits/HEAD",headers={"Accept":"application/vnd.github.sha","User-Agent":"EUREKA-Labs/1.0"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=10) as response:
        raw=response.read(524289)
    if len(raw)>524288:raise ValueError("Metadata response too large")
    return normalize(source_id,{"sha":raw.decode("ascii").strip()})

def changed(previous,current):
    if previous is None:return "initial_observation"
    if previous["source"]!=current["source"]:raise ValueError("Source mismatch")
    return "unchanged" if previous["revision"]==current["revision"] else "revision_changed"
