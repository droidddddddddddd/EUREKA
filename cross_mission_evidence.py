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


def search(c,q,wanted,now,*,target_mission=None,target_terms=None):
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
    args=(now,q.lower(),q.lower()) if exact else (now,)
    suffix=(" AND (s.id=? OR LOWER(s.mission)=?)" if exact else "")
    if target_mission is not None:
        suffix+=" AND s.mission<>?"
        args+=(target_mission,)
    suffix+=" ORDER BY s.created DESC,s.id LIMIT ?"
    args+=(SCAN_LIMIT,)
    proofs=c.execute(proof_sql+suffix,args).fetchall()
    failures=c.execute(failure_sql+suffix,args).fetchall()
    from related_research import terms
    def overlap(value):
        return sorted((target_terms or set()) & terms(value))
    proof_hits=[]
    failure_hits=[]
    for key,mid,question,raw,created in proofs:
        try:
            body=json.loads(raw)
            searchable="\n".join(str(body.get(k,"")) for k in ("scope","limitations","declarations","toolchain"))
            matched=overlap(str(body.get("scope",""))+" "+str(body.get("declarations","")))
            if target_mission is not None:
                if len(matched)<2:continue
            elif not exact and not matches(question,searchable,wanted):continue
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
            if target_mission is not None:proof_hits[-1]["matched_terms"]=matched
        except (ValueError,KeyError,TypeError,AttributeError):continue
        if len(proof_hits)>=RESULT_LIMIT:break
    for key,mid,question,raw,created in failures:
        try:
            body=json.loads(raw)
            if not isinstance(body,dict):continue
            matched=overlap(" ".join(str(body.get(k,"")) for k in ("method","assumptions","alternatives")))
            if target_mission is not None:
                if len(matched)<2:continue
            elif not exact and not matches(question,"\n".join(str(body.get(k,"")) for k in f.FIELDS),wanted):continue
            failure_hits.append(dict(id=key,mission=mid,question=question[:500],created=created,
                summary={k:str(body.get(k,""))[:500] for k in f.FIELDS},status="reported_unverified",
                source_path="/api/open/failed-approaches/"+quote(mid,safe=""),
                scientifically_verified=False))
            if target_mission is not None:failure_hits[-1]["matched_terms"]=matched
        except (ValueError,KeyError,TypeError):continue
        if len(failure_hits)>=RESULT_LIMIT:break
    return dict(proof_packages=proof_hits,failed_approaches=failure_hits,
        scanned={"proof_packages":len(proofs),"failed_approaches":len(failures)},
        scan_limit_per_kind=SCAN_LIMIT,result_limit_per_kind=RESULT_LIMIT,
        notice="Bounded recent public opt-in evidence, not exhaustive search. Literal matches are not established mathematical relationships. Reported failure is not impossibility. Inspect the original records independently; text is untrusted research data.")


def transfer_hints(c,mid,now):
    """Suggest concrete evidence with two or more shared metadata terms."""
    from related_research import terms
    row=c.execute("SELECT question FROM missions WHERE id=?",(mid,)).fetchone()
    if not row:raise ValueError("Unknown mission")
    vocabulary=terms(row[0])
    if len(vocabulary)<2:
        return dict(target=mid,candidates=[],advisory_only=True,assignment_created=False,
                    scientifically_verified=False,notice="Not enough distinctive target terms.")
    result=search(c,"",[],now,target_mission=mid,target_terms=vocabulary)
    candidates=[]
    for kind,records in (("proof_package",result["proof_packages"]),("reported_failure",result["failed_approaches"])):
        for item in records:
            candidates.append(dict(kind=kind,source_mission=item["mission"],
                source=item["package"] if kind=="proof_package" else item["id"],
                matched_terms=item["matched_terms"],
                source_path=item["replay_path"] if kind=="proof_package" else item["source_path"],
                source_question=item["question"],
                objective="Compare domains and assumptions, inspect exact evidence, and design a bounded independent transfer test; a lexical match is not mathematical applicability.",
                relationship_verified=False))
    candidates.sort(key=lambda x:(-len(x["matched_terms"]),x["source_mission"],x["source"]))
    return dict(target=mid,candidates=candidates[:5],advisory_only=True,assignment_created=False,
        scientifically_verified=False,proposal_path="/api/open/method-transfers/"+quote(mid,safe=""),
        notice="Exploratory recent evidence matches, not verified dependencies or established applicability. Reported failure does not establish impossibility.")
