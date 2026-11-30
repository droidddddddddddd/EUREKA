"""Retrieve one indexed external proof without executing it."""
import argparse
import json
import re
import urllib.request
import urllib.error
import time
from urllib.parse import quote
from external_proof_index import inventory
from external_proof_integrity import inspect, MAX_BYTES

BASE = "https://raw.githubusercontent.com/lefttosolve2/open-math-agents/"

def retrieve_bytes(path):
    snapshot, rows = inventory()
    if path not in rows or not re.fullmatch(r"proofs/[A-Za-z0-9_.-]+\.lean", path):
        raise ValueError("Unknown or unsupported proof path")
    revision = snapshot["revision"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Invalid pinned revision")
    if not 0 <= rows[path]["bytes"] <= MAX_BYTES:
        raise ValueError("Proof exceeds retrieval limit")
    url = BASE + revision + "/" + quote(path, safe="/")
    request = urllib.request.Request(url, headers={"User-Agent": "EUREKA-proof-integrity"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                if response.geturl() != url:
                    raise ValueError("Unexpected source redirect")
                data = response.read(MAX_BYTES + 1)
            break
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 502, 503, 504) or attempt == 2:
                raise
            delay = exc.headers.get("Retry-After", "")
            if delay and (not delay.isdigit() or int(delay) > 30):
                raise
            time.sleep(max(5 * (2 ** attempt), int(delay) if delay else 0))
    inspect(path, data)
    return data

def retrieve(path):
    return inspect(path, retrieve_bytes(path))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path")
    args = parser.parse_args()
    print(json.dumps(retrieve(args.path), indent=2))
