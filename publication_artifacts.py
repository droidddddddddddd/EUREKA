"""Operator-screened source downloads; never execute submitted code."""
import hashlib,time
from scientific_publications import schema as publication_schema,public
from formal_checker import job

def schema(c):
    publication_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS publication_artifacts(publication TEXT NOT NULL,artifact TEXT NOT NULL,source TEXT NOT NULL,sha256 TEXT NOT NULL,toolchain TEXT NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(publication,artifact))")

def release(c,publication,artifact,source,confirmed=False):
    if confirmed is not True:raise ValueError("Explicit source screening required")
    if not isinstance(source,str) or not 1<=len(source)<=64000 or "\x00" in source:raise ValueError("Invalid source")
    schema(c)
    if not public(c,publication):raise ValueError("Publication not released")
    j=job(c,artifact)
    row=c.execute("SELECT mission FROM scientific_publications WHERE id=?",(publication,)).fetchone()
    if j["mission"]!=row[0]:raise ValueError("Artifact mission mismatch")
    digest=hashlib.sha256(source.encode()).hexdigest()
    old=c.execute("SELECT sha256 FROM publication_artifacts WHERE publication=? AND artifact=?",(publication,artifact)).fetchone()
    if old and old[0]!=digest:raise ValueError("Immutable source release")
    if not old:c.execute("INSERT INTO publication_artifacts VALUES(?,?,?,?,?,?)",(publication,artifact,source,digest,j["source"]["toolchain"],int(time.time())))
    return dict(artifact=artifact,sha256=digest,formal_proof_verified=False,source_equivalence_verified=False)

def download(c,publication,artifact):
    schema(c)
    if not public(c,publication):return None
    row=c.execute("SELECT source,sha256,toolchain FROM publication_artifacts WHERE publication=? AND artifact=?",(publication,artifact)).fetchone()
    if not row:return None
    if hashlib.sha256(row[0].encode()).hexdigest()!=row[1]:raise ValueError("Source integrity mismatch")
    return dict(source=row[0],sha256=row[1],toolchain=row[2],formal_proof_verified=False,source_equivalence_verified=False)
