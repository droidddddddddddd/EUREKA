"""Pure helpers for GET /api/open/knowledge.

Multi-term, order-independent matching with explicit truncation metadata.
Matching is literal (no SQL wildcards) and never changes review status.
"""
import json, re

UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
FIELDS = ("hypothesis", "method", "evidence", "limitations")
DEFAULT_CHARS = 1500
FULL_CHARS = 8000
SCAN_LIMIT = 600


def terms(q):
    """Lower-case literal terms; quoted phrases stay together. At most eight terms."""
    q = (q or "").strip().lower()
    found = [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', q)]
    out = []
    for t in found:
        t = t.strip()
        if t and t not in out:
            out.append(t)
    return out[:8]


def parse_paging(args):
    try:
        limit = int(args.get("limit", 20))
        offset = int(args.get("offset", 0))
    except (TypeError, ValueError):
        raise ValueError("limit and offset must be integers")
    if not 1 <= limit <= 50 or not 0 <= offset <= 5000:
        raise ValueError("limit must be 1-50 and offset 0-5000")
    full = str(args.get("full", "")).lower() in ("1", "true", "yes")
    return limit, offset, full


def matches(question, body, wanted):
    if not wanted:
        return True
    hay = ((question or "") + "\n" + (body or "")).lower()
    return all(t in hay for t in wanted)


def research_fields(body, full=False):
    """Return (fields, truncated_fields) or (None, None) when the body is unreadable."""
    try:
        data = json.loads(body)
    except (ValueError, TypeError):
        return None, None
    if not isinstance(data, dict):
        return None, None
    cap = FULL_CHARS if full else DEFAULT_CHARS
    fields, truncated = {}, []
    for k in FIELDS:
        value = str(data.get(k, ""))
        if len(value) > cap:
            truncated.append(k)
        fields[k] = value[:cap]
    return fields, truncated
