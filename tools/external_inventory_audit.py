"""Compare pinned external inventory against upstream HEAD; never import or execute code."""
import json
import urllib.request
from external_proof_index import inventory

API = "https://api.github.com/repos/lefttosolve2/open-math-agents"

def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "EUREKA-inventory-audit", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)

def compare(local, remote):
    return {
        "added": sorted(remote.keys() - local.keys()),
        "removed": sorted(local.keys() - remote.keys()),
        "changed": sorted(p for p in local.keys() & remote.keys() if local[p]["git_blob"] != remote[p]["git_blob"]),
    }

def main():
    data, local = inventory()
    head = get_json(API + "/commits/HEAD")
    revision = head["sha"]
    tree = get_json(API + "/git/trees/" + head["commit"]["tree"]["sha"] + "?recursive=1")
    if tree.get("truncated"):
        raise RuntimeError("Incomplete upstream tree; refusing comparison")
    remote = {r["path"]: {"git_blob": r["sha"]} for r in tree["tree"]
              if r["type"] == "blob" and r["path"].startswith("proofs/") and r["path"].endswith(".lean")}
    changes = compare(local, remote)
    print(json.dumps({"pinned_revision": data["revision"], "upstream_revision": revision,
                      "local_count": len(local), "upstream_count": len(remote),
                      "counts": {k: len(v) for k, v in changes.items()},
                      "changes": changes, "verification": "metadata_only"}, indent=2))

if __name__ == "__main__":
    main()
