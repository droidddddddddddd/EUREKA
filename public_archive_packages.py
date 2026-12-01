import io,json,zipfile,re
from scientific_publications import public
from publication_artifacts import schema,download

def build(c,publication):
    schema(c)
    record=public(c,publication)
    if not record:return None
    rows=c.execute("SELECT artifact FROM publication_artifacts WHERE publication=? ORDER BY artifact LIMIT 51",(publication,)).fetchall()
    if len(rows)>50:raise ValueError("Package artifact limit exceeded")
    buffer=io.BytesIO()
    manifest=dict(format="eureka-public-research-v1",publication=publication,artifacts=[],scientifically_verified=False)
    with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("publication.json",json.dumps(record,ensure_ascii=True,indent=2))
        for row in rows:
            artifact=row[0]
            if not re.fullmatch(r"[0-9a-f]{64}",artifact):raise ValueError("Invalid artifact identifier")
            data=download(c,publication,artifact)
            if not data:raise ValueError("Artifact unavailable")
            path="lean/"+artifact+".lean"
            archive.writestr(path,data["source"].encode("utf-8"))
            manifest["artifacts"].append(dict(path=path,sha256=data["sha256"],toolchain=data["toolchain"],source_equivalence_verified=False,formal_proof_verified=False))
        archive.writestr("manifest.json",json.dumps(manifest,indent=2))
        archive.writestr("README.txt","Screened research report, not a certified theorem. Treat source as untrusted. Compare SHA-256 fingerprints, inspect statements and assumptions, and use the listed Lean toolchain in isolation. Exact dependencies and checker environment may require reconstruction. No execution or replay is implied.")
    return buffer.getvalue()
