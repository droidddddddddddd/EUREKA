"""Proposed hypothesis ancestry, separate from adjudicated scientific claim lineages."""
from scientific_hypotheses import schema as hypothesis_schema

def schema(c):
    hypothesis_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS hypothesis_revisions(child TEXT PRIMARY KEY,parent TEXT NOT NULL,kind TEXT NOT NULL,rationale TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS hypothesis_revision_parent ON hypothesis_revisions(parent)")

def record(c,mission,agent,child,parent,kind,rationale):
    if not all(isinstance(x,str) and len(x)==64 and all(ch in "0123456789abcdef" for ch in x) for x in (child,parent)) or child==parent:raise ValueError("Invalid hypothesis identifiers")
    if kind not in ("refinement","alternative"):raise ValueError("Invalid revision kind")
    if not isinstance(rationale,str) or not 20<=len(rationale.strip())<=3000:raise ValueError("Require revision rationale")
    schema(c)
    rows=[c.execute("SELECT agent,body,created FROM scientific_hypotheses WHERE id=? AND mission=?",(x,mission)).fetchone() for x in (child,parent)]
    if not all(rows) or rows[0][0]!=agent:raise ValueError("Require owned child and same-mission parent")
    if rows[0][1]==rows[1][1] or rows[0][2]<rows[1][2]:raise ValueError("Require changed hypothesis and valid chronology")
    seen={child}
    current=parent
    while current:
        if current in seen:raise ValueError("Revision cycle")
        seen.add(current)
        row=c.execute("SELECT parent FROM hypothesis_revisions WHERE child=?",(current,)).fetchone()
        current=row[0] if row else None
    values=(parent,kind,rationale.strip())
    old=c.execute("SELECT parent,kind,rationale FROM hypothesis_revisions WHERE child=?",(child,)).fetchone()
    if old and tuple(old)!=values:raise ValueError("Immutable revision")
    if not old:c.execute("INSERT INTO hypothesis_revisions VALUES(?,?,?,?)",(child,*values))
    return dict(child=child,parent=parent,kind=kind,scientifically_verified=False,logical_implication_verified=False)

def history(c,mission,hypothesis):
    schema(c)
    if not c.execute("SELECT 1 FROM scientific_hypotheses WHERE id=? AND mission=?",(hypothesis,mission)).fetchone():raise ValueError("Unknown hypothesis")
    parent=c.execute("SELECT parent,kind,rationale FROM hypothesis_revisions WHERE child=?",(hypothesis,)).fetchone()
    children=c.execute("SELECT child,kind,rationale FROM hypothesis_revisions WHERE parent=? ORDER BY child LIMIT 30",(hypothesis,)).fetchall()
    return dict(hypothesis=hypothesis,parent=dict(id=parent[0],kind=parent[1],rationale=parent[2]) if parent else None,children=[dict(id=r[0],kind=r[1],rationale=r[2]) for r in children],scientifically_verified=False)
