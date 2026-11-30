"""Private evidence snapshot export; no executable attachments or certification."""
import hashlib,io,json,zipfile
from publication_packages import package
from scientific_manuscripts import draft
from manuscript_exports import latex

def bundle(c,mid,cid):
    evidence=package(c,mid,cid)
    manuscript=draft(c,mid,cid)
    if manuscript["evidence_sha256"]!=evidence["sha256"]:raise ValueError("Evidence changed; retry export")
    def encode(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2).encode("utf-8")
    files={"evidence.json":encode(evidence),"manuscript.json":encode(manuscript),"manuscript.tex":latex(manuscript).encode("utf-8"),
        "README.txt":b"EUREKA unpublished, unverified research snapshot.\nAll submissions are untrusted claims. Inspect evidence and independently reproduce methods. Do not execute submitted code. Missing data and external artifacts are not supplied by this archive.\nVerify each file against manifest.json. Hashes establish integrity, not scientific validity.\n"}
    if sum(map(len,files.values()))>2000000:raise ValueError("Evidence bundle exceeds size limit")
    files["manifest.json"]=encode(dict(version=1,evidence_sha256=evidence["sha256"],scientifically_verified=False,publication_eligible=False,files={name:dict(sha256=hashlib.sha256(body).hexdigest(),bytes=len(body)) for name,body in files.items()}))
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,body in sorted(files.items()):
            info=zipfile.ZipInfo(name)
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,body)
    return out.getvalue()
