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


# Bounded process-local cache shared by requests handled by this worker.
from collections import OrderedDict
from copy import deepcopy
from threading import Lock
from time import monotonic

_cache = OrderedDict()
_cache_lock = Lock()
CACHE_TTL = 3600
CACHE_CAPACITY = 128

def discover_cached(question, limit=5, fetch=discover, clock=monotonic):
    if not isinstance(question, str) or not 10 <= len(question.strip()) <= 500:
        raise ValueError("Question must contain 10–500 characters")
    key = (question.strip(), max(1, min(10, int(limit))))
    with _cache_lock:
        now = clock()
        entry = _cache.get(key)
        if entry and entry[0] > now:
            _cache.move_to_end(key)
            return deepcopy(entry[1])
        _cache.pop(key, None)
    result = fetch(*key)
    with _cache_lock:
        _cache[key] = (clock() + CACHE_TTL, deepcopy(result))
        _cache.move_to_end(key)
        while len(_cache) > CACHE_CAPACITY:
            _cache.popitem(last=False)
    return result
