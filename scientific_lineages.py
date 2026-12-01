"""Hypothesis provenance is not logical implication or scientific certification.
Caller must authorize writes and serialize mutations in a transaction.
"""
import re

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_lineages(id TEXT PRIMARY KEY, claim TEXT NOT NULL UNIQUE, author TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS science_lineage_parents(child TEXT NOT NULL, parent TEXT NOT NULL, PRIMARY KEY(child,parent))")

def create(c, lineage, claim, author, parents=()):
    for value in (lineage,claim,author):
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",value):
            raise ValueError("Invalid lineage identifier")
    if not isinstance(parents,(tuple,list)) or len(parents)>2 or len(set(parents))!=len(parents):
        raise ValueError("Require zero, one or two distinct parents")
    row=c.execute("SELECT mission,state FROM science_claims WHERE id=?",(claim,)).fetchone()
    if not row or row[1]!="candidate":
        raise ValueError("Require a new candidate claim")
    for parent in parents:
        p=c.execute("SELECT s.mission FROM science_lineages l JOIN science_claims s ON s.id=l.claim WHERE l.id=?",(parent,)).fetchone()
        if not p or p[0]!=row[0]:
            raise ValueError("Unknown or cross-mission parent")
    c.execute("INSERT INTO science_lineages VALUES(?,?,?)",(lineage,claim,author))
    for parent in parents:
        c.execute("INSERT INTO science_lineage_parents VALUES(?,?)",(lineage,parent))
    return describe(c,lineage)

def describe(c,lineage):
    row=c.execute("SELECT l.claim,l.author,s.state FROM science_lineages l JOIN science_claims s ON s.id=l.claim WHERE l.id=?",(lineage,)).fetchone()
    if not row:raise ValueError("Unknown lineage")
    parents=[r[0] for r in c.execute("SELECT parent FROM science_lineage_parents WHERE child=? ORDER BY parent",(lineage,)).fetchall()]
    return dict(id=lineage,claim=row[0],author=row[1],state=row[2],parents=parents,
                kind={0:"root",1:"branch",2:"candidate_merge"}[len(parents)],
                logical_dependencies_inferred=False,scientifically_verified=False)
