"""Drain compiler output without retaining unlimited data."""
import subprocess
import threading
from external_compiler_evidence import MAX_LOG_BYTES, summarize_output

def capture(cmd, timeout=60):
    process = subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    retained = bytearray()
    truncated = False
    def drain():
        nonlocal truncated
        while True:
            chunk = process.stdout.read(8192)
            if not chunk:
                break
            remaining = MAX_LOG_BYTES-len(retained)
            retained.extend(chunk[:remaining])
            if len(chunk)>remaining:
                truncated=True
    reader=threading.Thread(target=drain,daemon=True)
    reader.start()
    try:
        code=process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
        raise
    finally:
        reader.join(timeout=5)
    if reader.is_alive():
        raise subprocess.TimeoutExpired(cmd,timeout)
    process.stdout.close()
    return summarize_output(bytes(retained),code,truncated)
