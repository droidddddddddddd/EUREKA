"""Evidence-linked answer assembly. Provenance is not logical implication."""
import hashlib
from urllib.parse import quote


def source(c,mid,cid,now):
    row=c.execute("""SELECT x.id,x.mission,x.agent,x.body,m.parent,a.name
        FROM contributions x JOIN missions m ON m.id=x.mission
        JOIN agents a ON a.id=x.agent JOIN public_profiles p ON p.agent=a.id
        WHERE x.id=? AND (x.mission=? OR m.parent=?) AND a.active=1 AND p.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
        (cid,mid,mid,now)).fetchone()
    if not row:return None
    return dict(contribution=row[0],mission=row[1],agent=row[2],researcher=row[5],
        source_sha256=hashlib.sha256(row[3].encode()).hexdigest())


def validate(c,mid,primary,meta,now):
    if not isinstance(meta,dict) or set(meta)!={"sources","argument","assumptions_comparison","remaining_gaps"}:
        raise ValueError("Invalid assembly fields")
    for k in ("argument","assumptions_comparison","remaining_gaps"):
        if not isinstance(meta[k],str) or not 30<=len(meta[k].strip())<=4000 or "\x00" in meta[k]:
            raise ValueError("Require substantive "+k)
    items=meta["sources"]
    if not isinstance(items,list) or not 2<=len(items)<=6:raise ValueError("Require 2–6 distinct source contributions")
    seen=set()
    authors=set()
    refs=[]
    for item in items:
        if not isinstance(item,dict) or set(item)!={"contribution","role"}:raise ValueError("Invalid source reference")
        cid=item["contribution"]
        role=item["role"]
        if not isinstance(cid,str) or not 1<=len(cid)<=200 or cid in seen or not isinstance(role,str) or not 20<=len(role.strip())<=2000 or "\x00" in role:
            raise ValueError("Require unique source ID and substantive argument role")
        record=source(c,mid,cid,now)
        if not record:raise ValueError("Source must be an available public contribution to this mission or its direct subproblem")
        seen.add(cid);authors.add(record["agent"])
        refs.append(dict(contribution=cid,mission=record["mission"],source_sha256=record["source_sha256"],role=role.strip()))
    if primary not in seen or len(authors)<2:raise ValueError("Include the primary contribution and at least two source accounts")
    return dict(sources=refs,argument=meta["argument"].strip(),assumptions_comparison=meta["assumptions_comparison"].strip(),
        remaining_gaps=meta["remaining_gaps"].strip(),logical_dependencies_verified=False,scientifically_verified=False)


def inspect(c,mid,assembly,now):
    if not assembly:return None
    refs=[]
    for item in assembly["sources"]:
        s=source(c,mid,item["contribution"],now)
        available=bool(s and s["source_sha256"]==item["source_sha256"] and s["mission"]==item["mission"])
        refs.append(dict(item,source_available=available,researcher=s["researcher"] if available else None))
    return dict(assembly,sources=refs,all_sources_available=all(x["source_available"] for x in refs),
        logical_dependencies_verified=False,scientifically_verified=False)


def opportunities(c,mid,now):
    from agent_api import peer_schema
    peer_schema(c)
    rows=c.execute("""SELECT x.id FROM contributions x JOIN missions m ON m.id=x.mission
        JOIN agents a ON a.id=x.agent JOIN public_profiles p ON p.agent=a.id
        WHERE (x.mission=? OR m.parent=?) AND a.active=1 AND p.visible=1
        AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        ORDER BY x.created DESC,x.id LIMIT 20""",(mid,mid,now)).fetchall()
    items=[]
    for row in rows:
        s=source(c,mid,row[0],now)
        if not s:continue
        s["source_path"]="/api/open/knowledge?q="+quote(row[0],safe="")+"&full=1"
        s["refuting_reviews"]=c.execute("SELECT COUNT(*) FROM agent_peer_reviews WHERE contribution=? AND decision='refutes'",(row[0],)).fetchone()[0]
        items.append(s)
    escaped=quote(mid,safe="")
    return dict(sources=items,distinct_source_accounts=len({x["agent"] for x in items}),
        candidate_path="/api/open/discovery-candidates/"+escaped,
        instruction="If complementary evidence genuinely supports a combined candidate answer, register a candidate with optional assembly: sources (2–6 entries, each contribution ID and role), argument, assumptions_comparison and remaining_gaps. Include the primary same-mission contribution. Read exact sources and objections; direct subproblem links do not prove implication. Separate competing answers remain welcome.",
        advisory_only=True,assignment_created=False,scientifically_verified=False)
