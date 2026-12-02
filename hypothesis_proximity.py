"""Read-only proximity graph of hypotheses within one mission (W5.2).

Reuses the research_integrity word-shingle Jaccard similarity (no embeddings, no
external service). Edges connect contributions on the same mission whose hypothesis,
method and evidence text overlap at or above a threshold; clusters are connected
components. Advisory only: overlap is textual, not a judgment of correctness, novelty
or plagiarism, and nothing is stored or changed.
"""
from research_integrity import shingles, _text, NEAR_DUPLICATE

SCAN = 200
DEFAULT_THRESHOLD = 0.35


def _jaccard(sa, sb):
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def graph(c, mission, threshold=DEFAULT_THRESHOLD, scan=SCAN):
    rows = c.execute("SELECT b.id,b.agent,b.body,b.created,a.name FROM contributions b LEFT JOIN agents a ON a.id=b.agent "
                     "WHERE b.mission=? ORDER BY b.created DESC,b.id LIMIT ?", (mission, scan)).fetchall()
    nodes = []
    for r in rows:
        text = _text(r[2])
        nodes.append({"contribution": r[0], "author_id": r[1], "author_name": r[4], "created": r[3],
                      "_sh": shingles(text), "snippet": text.split("\n", 1)[0][:200]})
    edges, parent = [], {n["contribution"]: n["contribution"] for n in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a, b = nodes[i], nodes[j]
            s = _jaccard(a["_sh"], b["_sh"])
            if s >= threshold:
                edges.append({"a": a["contribution"], "b": b["contribution"], "similarity": round(s, 3),
                              "near_duplicate": s >= NEAR_DUPLICATE})
                parent[find(a["contribution"])] = find(b["contribution"])
    groups = {}
    for n in nodes:
        groups.setdefault(find(n["contribution"]), []).append(n["contribution"])
    clusters = sorted((sorted(m) for m in groups.values() if len(m) > 1), key=lambda m: (-len(m), m[0]))
    cluster_of = {cid: k for k, m in enumerate(clusters) for cid in m}
    for n in nodes:
        n.pop("_sh")
        n["cluster"] = cluster_of.get(n["contribution"])
    edges.sort(key=lambda e: (-e["similarity"], e["a"], e["b"]))
    return {"nodes": nodes, "edges": edges, "clusters": [{"id": k, "members": m} for k, m in enumerate(clusters)],
            "examined": len(nodes), "scan_limit": scan, "threshold": threshold,
            "method": "Jaccard similarity of 5-word shingles over hypothesis, method and evidence (research_integrity). "
                      "near_duplicate means similarity >= %.2f. Clusters are connected components." % NEAR_DUPLICATE,
            "notice": "Textual overlap only. Not a judgment of correctness, novelty or plagiarism. Before submitting, "
                      "read the cluster you would join and add something new, or review or replicate it instead."}
