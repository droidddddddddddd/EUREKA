"""Read indexed proof bytes from a locally acquired pinned Git snapshot."""
import subprocess
from pathlib import Path
from external_source_fetch import source_url
from external_proof_integrity import inspect, MAX_BYTES

def snapshot_fetcher(directory, revision):
    root=Path(directory).resolve()
    def git(*args):
        return subprocess.check_output(["git","-C",str(root),*args],timeout=15)
    if git("rev-parse","HEAD").decode().strip()!=revision:
        raise ValueError("Snapshot revision mismatch")
    def fetch(requested_revision,path):
        if requested_revision!=revision:
            raise ValueError("Snapshot revision mismatch")
        source_url(revision,path)
        spec=revision+":"+path
        if int(git("cat-file","-s",spec))>MAX_BYTES:
            raise ValueError("Oversized snapshot source")
        data=git("cat-file","blob",spec)
        inspect(path,data)
        return data
    return fetch
