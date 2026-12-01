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
