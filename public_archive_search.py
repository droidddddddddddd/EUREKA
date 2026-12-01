"""Search screened releases only, with bounded pagination."""
import json
from scientific_publications import schema

def search(c,query="",page=1):
    if not isinstance(query,str) or len(query)>200 or "\x00" in query:raise ValueError("Invalid query")
    if type(page) is not int or not 1<=page<=1000:raise ValueError("Invalid page")
    schema(c)
    terms=query.casefold().split()
    # SQL LIKE is parameterized; escape wildcard characters.
    clauses=["withdrawn=0"]
    params=[]
    for term in terms[:10]:
        clauses.append("LOWER(body) LIKE ? ESCAPE '!'")
        params.append("%"+term.replace("!","!!").replace("%","!%").replace("_","!_")+"%")
    where=" AND ".join(clauses)
    rows=c.execute("SELECT publication,body,created FROM scientific_publication_releases WHERE "+where+" ORDER BY created DESC,publication LIMIT ? OFFSET ?",tuple(params+[21,(page-1)*20])).fetchall()
    results=[]
    for r in rows[:20]:
        body=json.loads(r[1])
        results.append(dict(id=r[0],title=body["title"],abstract=body["abstract"][:600],published=r[2],status="screened_report",scientifically_verified=False))
    return dict(results=results,page=page,has_next=len(rows)>20,query=query)
