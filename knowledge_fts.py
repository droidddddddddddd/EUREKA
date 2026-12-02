"""Additive Postgres full-text prefilter for GET /api/open/knowledge (W3a).

Matching semantics do not change: every candidate is still checked with the literal
all-terms rule in knowledge_search.matches. The index only lets the endpoint find
matching contributions older than the recent-scan window (SCAN_LIMIT), so results are
a superset of the previous behaviour. SQLite (tests, local dev) keeps the recent scan.

DDL is additive and idempotent (CREATE INDEX IF NOT EXISTS, expression GIN indexes on
existing columns); nothing is rewritten or dropped. Text is capped with left(...) so a
very long body can never exceed the tsvector size limit and break an INSERT.
EUREKA_KNOWLEDGE_FTS=off disables the prefilter (indexes are harmless if left).
"""
import os, re

INDEXES = (
    "CREATE INDEX IF NOT EXISTS contributions_body_fts ON contributions USING GIN (to_tsvector('simple', left(body, 100000)))",
    "CREATE INDEX IF NOT EXISTS missions_question_fts ON missions USING GIN (to_tsvector('simple', left(question, 20000)))",
)
FTS_LIMIT = 2000
TOKEN = re.compile(r"[a-z0-9]+")


def is_postgres(c):
    from storage import Postgres
    return isinstance(c, Postgres)


def enabled(c):
    return is_postgres(c) and os.getenv("EUREKA_KNOWLEDGE_FTS", "on").strip().lower() not in ("0", "off", "false", "no")


def ensure_indexes(c):
    for sql in INDEXES:
        c.execute(sql)


def tsquery(term):
    """Prefix tsquery built only from [a-z0-9] tokens (safe to pass as a parameter), or None."""
    toks = TOKEN.findall(term.lower())
    return " & ".join(t + ":*" for t in toks[:8]) if toks else None


def clauses(wanted):
    """SQL fragment and args: each term must appear in the body or the mission question."""
    parts, args = [], []
    for t in wanted:
        q = tsquery(t)
        if q is None:
            continue
        # Subqueries keep each side index-usable (an OR across the join would not be).
        parts.append("(b.id IN (SELECT x.id FROM contributions x WHERE to_tsvector('simple', left(x.body, 100000)) @@ to_tsquery('simple', ?))"
                     " OR b.mission IN (SELECT y.id FROM missions y WHERE to_tsvector('simple', left(y.question, 20000)) @@ to_tsquery('simple', ?)))")
        args += [q, q]
    return " AND ".join(parts), args


def merge(recent, indexed):
    """Union by id, ordered like the original query (created DESC, id)."""
    seen, out = set(), []
    for r in list(recent) + list(indexed):
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        out.append(r)
    out.sort(key=lambda r: (-int(r["created"] or 0), str(r["id"])))
    return out
