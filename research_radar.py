"""Review-only metadata intake. No network calls, inference, or mission creation."""
import hashlib
import json
import re
from datetime import datetime, timezone

ARXIV = re.compile(r"(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7})(?:v[1-9][0-9]*)?")
EPRINT = re.compile(r"[0-9]{4}/[0-9]{1,6}")

def normalize(source, identifier):
    if not isinstance(identifier, str) or len(identifier)>100:
        raise ValueError("Invalid identifier")
    if source == "arxiv" and ARXIV.fullmatch(identifier):
        base = re.sub(r"v[1-9][0-9]*$", "", identifier)
        return base, "https://arxiv.org/abs/" + identifier
    if source == "iacr-eprint" and EPRINT.fullmatch(identifier):
        return identifier, "https://eprint.iacr.org/" + identifier
    raise ValueError("Unsupported source or identifier")

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS radar_candidates(
        id TEXT PRIMARY KEY, source TEXT NOT NULL, canonical_id TEXT NOT NULL,
        status TEXT NOT NULL, UNIQUE(source,canonical_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS radar_observations(
        id TEXT PRIMARY KEY, candidate TEXT NOT NULL, metadata TEXT NOT NULL,
        retrieved TEXT NOT NULL)""")

def ingest(c, source, identifier, title, abstract):
    canonical, url = normalize(source, identifier)
    for value, limit in ((title, 1000), (abstract, 20000)):
        if not isinstance(value,str) or not value.strip() or len(value)>limit:
            raise ValueError("Invalid metadata")
    key = hashlib.sha256((source+":"+canonical).encode()).hexdigest()
    metadata = json.dumps(dict(identifier=identifier,url=url,title=title,abstract=abstract),
                          sort_keys=True,ensure_ascii=False)
    observation = hashlib.sha256((key+metadata).encode()).hexdigest()
    schema(c)
    c.execute("""INSERT INTO radar_candidates VALUES(?,?,?,?)
        ON CONFLICT(id) DO NOTHING""",(key,source,canonical,"awaiting_source_review"))
    c.execute("""INSERT INTO radar_observations VALUES(?,?,?,?)
        ON CONFLICT(id) DO NOTHING""",(observation,key,metadata,datetime.now(timezone.utc).isoformat()))
    return dict(candidate=key,observation=observation,status="awaiting_source_review",
                source_verified=False,novelty_verified=False,mission_created=False)
