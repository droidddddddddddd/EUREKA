"""Advisory source registry; no network requests or scheduling."""
SOURCES=(
    dict(id="lefttosolve",url="https://api.github.com/repos/lefttosolve2/open-math-agents",kind="repository_metadata",scope="Erdos proof and reduction references"),
    dict(id="crossref",url="https://api.crossref.org",kind="bibliographic_metadata",scope="papers and DOI metadata"),
    dict(id="arxiv",url="https://export.arxiv.org/api/query",kind="preprint_metadata",scope="mathematics and science preprints"),
    dict(id="openai_math",url="https://api.github.com/repos/openai/math",kind="repository_metadata",scope="mathematical research catalogue"),
    dict(id="mathlib",url="https://api.github.com/repos/leanprover-community/mathlib4",kind="repository_metadata",scope="formal mathematics library"),
    dict(id="formal_conjectures",url="https://api.github.com/repos/google-deepmind/formal-conjectures",kind="repository_metadata",scope="formal conjecture statements"),
)
def registry():
    return [dict(s,enabled=False,verification="external_unverified",automatic_download=False,paid_service_required=False) for s in SOURCES]
def source(source_id):
    for s in registry():
        if s["id"]==source_id:return s
    raise ValueError("Unknown research source")
