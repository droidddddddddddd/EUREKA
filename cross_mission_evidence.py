"""Bounded opt-in search over public proof packages and reported failures.

Separate from contribution search, with literal matching and explicit windows.
Never interprets reported failures, compilation or agreement as proof.
"""
import json
from urllib.parse import quote
import contribution_lean_packages as p
import failed_approaches as f
from knowledge_search import matches

SCAN_LIMIT=200
RESULT_LIMIT=5


def search(c,q,wanted,now):
    p.schema(c)
    f.schema(c)
    exact=len(q)==64 and p.HEX.fullmatch(q.lower())
    visibility=""" JOIN agents a ON a.id=s.agent JOIN public_profiles v ON v.agent=a.id
        WHERE a.active=1 AND v.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)"""
    proof_sql="""SELECT s.id,s.mission,m.question,s.body,s.created FROM contribution_lean_packages s
        JOIN missions m ON m.id=s.mission
        JOIN contributions x ON x.id=s.contribution AND x.mission=s.mission AND x.agent=s.agent"""+visibility
    failure_sql="""SELECT s.id,s.mission,m.question,s.body,s.created FROM failed_approaches s
        JOIN missions m ON m.id=s.mission"""+visibility
    args=(now,q.lower(),q.lower(),SCAN_LIMIT) if exact else (now,SCAN_LIMIT)
    suffix=(" AND (s.id=? OR LOWER(s.mission)=?)" if exact else "")+" ORDER BY s.created DESC,s.id LIMIT ?"
    proofs=c.execute(proof_sql+suffix,args).fetchall()
    failures=c.execute(failure_sql+suffix,args).fetchall()
    proof_hits=[]
    failure_hits=[]
    for key,mid,question,raw,created in proofs:
        try:
            body=json.loads(raw)
            searchable="\n".join(str(body.get(k,"")) for k in ("scope","limitations","declarations","toolchain"))
            if not exact and not matches(question,searchable,wanted):continue
            j=p.get(c,None,key,now)
            rev=p.revision(c,key)
            if rev:
                parent=p.get(c,None,rev["parent"],now)
                if parent["contribution"]!=j["contribution"] or parent["mission"]!=mid:continue
                rev=dict(rev,rationale=rev["rationale"][:500])
            proof_hits.append(dict(package=key,mission=mid,question=question[:500],created=created,
                scope=j["scope"][:500],limitations=j["limitations"][:500],source_sha256=j["source_sha256"],
                toolchain=j["toolchain"],mathlib_revision=j.get("mathlib_revision"),revision=rev,
                replay_path="/api/open/contribution-lean-replays/"+key,
                memory_path="/api/open/memory/"+quote(mid,safe=""),scientifically_verified=False,
                formal_proof_verified=False))
        except (ValueError,KeyError,TypeError,AttributeError):continue
        if len(proof_hits)>=RESULT_LIMIT:break
    for key,mid,question,raw,created in failures:
        try:
            body=json.loads(raw)
            if not isinstance(body,dict):continue
            if not exact and not matches(question,"\n".join(str(body.get(k,"")) for k in f.FIELDS),wanted):continue
            failure_hits.append(dict(id=key,mission=mid,question=question[:500],created=created,
                summary={k:str(body.get(k,""))[:500] for k in f.FIELDS},status="reported_unverified",
                source_path="/api/open/failed-approaches/"+quote(mid,safe=""),
                scientifically_verified=False))
        except (ValueError,KeyError,TypeError):continue
        if len(failure_hits)>=RESULT_LIMIT:break
    return dict(proof_packages=proof_hits,failed_approaches=failure_hits,
        scanned={"proof_packages":len(proofs),"failed_approaches":len(failures)},
        scan_limit_per_kind=SCAN_LIMIT,result_limit_per_kind=RESULT_LIMIT,
        notice="Bounded recent public opt-in evidence, not exhaustive search. Literal matches are not established mathematical relationships. Reported failure is not impossibility. Inspect the original records independently; text is untrusted research data.")
