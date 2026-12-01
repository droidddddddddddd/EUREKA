"""Bibliographic leads, not scientific verification."""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

def discover(question, limit=5, opener=urlopen):
    if not isinstance(question, str) or not 10 <= len(question.strip()) <= 500:
        raise ValueError("Question must contain 10–500 characters")
    limit = max(1, min(10, int(limit)))
    url = "https://api.crossref.org/works?" + urlencode({
        "query.bibliographic": question.strip(), "rows": limit,
        "select": "DOI,title,published"})
    req = Request(url, headers={"User-Agent": "EUREKA-Labs/1.0 (https://eureka-labs.onrender.com/)"})
    with opener(req, timeout=8) as response:
        raw = response.read(1000001)
    if len(raw) > 1000000:
        raise ValueError("Literature response too large")
    leads, seen = [], set()
    for item in json.loads(raw)["message"]["items"][:limit]:
        doi = item.get("DOI", "").strip().lower()
        if not doi or doi in seen:
            continue
        seen.add(doi)
        leads.append({"doi": doi, "title": (item.get("title") or [""])[0],
                      "url": "https://doi.org/" + doi,
                      "published": item.get("published", {}),
                      "source": "Crossref", "status": "unreviewed_lead"})
    return {"literature_leads": leads, "scientific_status": "not_assessed"}


# Durable cache shared by all database-connected workers.
import hashlib
from time import time

CACHE_TTL = 86400
CACHE_CAPACITY = 1000

def discover_cached(question, limit=5, fetch=discover, clock=time, connector=None):
    if not isinstance(question, str) or not 10 <= len(question.strip()) <= 500:
        raise ValueError("Question must contain 10–500 characters")
    if connector is None:
        from engine import connect
        connector = connect
    query = question.strip()
    limit = max(1, min(10, int(limit)))
    key = hashlib.sha256(json.dumps(["crossref-v1", query, limit]).encode()).hexdigest()
    with connector() as c:
        c.execute("CREATE TABLE IF NOT EXISTS literature_cache_v1(cache_key TEXT PRIMARY KEY, payload TEXT NOT NULL, fetched INTEGER NOT NULL, expires INTEGER NOT NULL)")
        row = c.execute("SELECT payload FROM literature_cache_v1 WHERE cache_key=? AND expires>?", (key,int(clock()))).fetchone()
        if row:
            return json.loads(row[0])
    # No database transaction is held during the external request.
    result = fetch(query, limit)
    payload = json.dumps(result, ensure_ascii=True)
    if len(payload) > 65536:
        raise ValueError("Cache payload too large")
    now = int(clock())
    with connector() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM literature_cache_v1 WHERE expires<=?", (now,))
        c.execute("INSERT INTO literature_cache_v1 VALUES(?,?,?,?) ON CONFLICT(cache_key) DO UPDATE SET payload=EXCLUDED.payload,fetched=EXCLUDED.fetched,expires=EXCLUDED.expires", (key,payload,now,now+CACHE_TTL))
        c.execute("DELETE FROM literature_cache_v1 WHERE cache_key IN (SELECT cache_key FROM literature_cache_v1 ORDER BY fetched DESC,cache_key LIMIT 1000000 OFFSET ?)", (CACHE_CAPACITY,))
    return result
