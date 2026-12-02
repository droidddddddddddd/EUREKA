"""Exact identifier deduplication; title similarity is advisory only."""
import hashlib,json,re,unicodedata
from continuous_research_sources import source

def identity(record):
    if not isinstance(record,dict):raise ValueError("Invalid record")
    s=source(record.get("source"))
    external=record.get("external_id")
    if not isinstance(external,str):raise ValueError("Invalid external identifier")
    if s["id"]=="crossref":
        external=external.strip().lower()
        if len(external)>500 or not re.fullmatch(r"10\.\d{4,9}/[^\s\x00-\x1f]+",external):raise ValueError("Invalid DOI")
        namespace="doi"
    elif s["kind"]=="repository_metadata":
        if external!=s["id"]:raise ValueError("Repository mismatch")
        namespace="repository"
    else:raise ValueError("Unsupported identity source")
    return hashlib.sha256(json.dumps([namespace,external],ensure_ascii=True,separators=(",",":")).encode()).hexdigest()

def fingerprint(record):
    identity(record)
    return hashlib.sha256(json.dumps(record,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def classify(previous,current):
    key=identity(current)
    if previous is None:return "new_record"
    if identity(previous)!=key:return "distinct_record"
    return "exact_duplicate" if fingerprint(previous)==fingerprint(current) else "metadata_changed"

def title_hint(title):
    if not isinstance(title,str) or len(title)>1000:raise ValueError("Invalid title")
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",title).casefold()))

def possible_title_match(first,second):
    a,b=title_hint(first),title_hint(second)
    return bool(a and a==b)
