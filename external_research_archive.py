"""External research references. Never count imported work as a EUREKA discovery."""
import hashlib,json,re
SOURCE="https://github.com/lefttosolve2/open-math-agents"
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS external_research_archive(id TEXT PRIMARY KEY,problem TEXT,body TEXT)")
def register_reference(c,problem,path,revision,author,license_id,kind):
    if not isinstance(problem,str) or not 1<=len(problem)<=200:raise ValueError("Invalid problem")
    if not re.fullmatch(r"(proofs|statements|reductions)/[A-Za-z0-9_.-]+\.lean",path):raise ValueError("Invalid source path")
    if not re.fullmatch(r"[0-9a-f]{40}",revision):raise ValueError("Pinned revision required")
    if not isinstance(author,str) or not 1<=len(author)<=200:raise ValueError("Source attribution required")
    if license_id not in ("Apache-2.0","CC-BY-SA-4.0","reference-only"):raise ValueError("License review required")
    if kind not in ("proof","statement","reduction"):raise ValueError("Invalid kind")
    if path.split("/")[0]!={"proof":"proofs","statement":"statements","reduction":"reductions"}[kind]:raise ValueError("Path kind mismatch")
    body=dict(problem=problem,source=SOURCE,source_url=SOURCE+"/blob/"+revision+"/"+path,revision=revision,path=path,author=author,license=license_id,kind=kind,origin="external",local_replay_verified=False,statement_fidelity_verified=False,novelty_verified=False,championship_points=0)
    encoded=json.dumps(body,sort_keys=True,separators=(",",":"))
    key=hashlib.sha256((revision+"/"+path).encode()).hexdigest()
    schema(c)
    c.execute("INSERT INTO external_research_archive VALUES(?,?,?) ON CONFLICT DO NOTHING",(key,problem,encoded))
    if c.execute("SELECT body FROM external_research_archive WHERE id=?",(key,)).fetchone()[0]!=encoded:raise ValueError("Conflicting attribution")
    return dict(body,id=key)
def references(c,problem):
    schema(c)
    return [dict(json.loads(r[1]),id=r[0]) for r in c.execute("SELECT id,body FROM external_research_archive WHERE problem=? ORDER BY id LIMIT 50",(problem,)).fetchall()]
