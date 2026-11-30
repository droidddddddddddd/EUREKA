"""Bounded integrity worker. Fetch callback must return pinned source bytes.
No compilation, network access or paid inference is performed here.
"""
from external_verification_queue import claim_next, complete

def process_batch(connection_factory, fetch_source, limit=10):
    if type(limit) is not int or not 1<=limit<=25:
        raise ValueError("Invalid worker limit")
    results=[]
    for _ in range(limit):
        with connection_factory() as c:
            job=claim_next(c)
        if job is None:break
        try:
            data=fetch_source(job["revision"],job["path"])
            with connection_factory() as c:
                receipt=complete(c,job["id"],job["lease_token"],data)
            results.append({"id":job["id"],"status":"integrity_checked","receipt":receipt})
        except (OSError,ValueError,TypeError) as exc:
            results.append({"id":job["id"],"path":job["path"],"status":"retry_after_lease_expiry","error_type":type(exc).__name__,"http_status":getattr(exc,"code",None),"validation_error":str(exc)[:200] if isinstance(exc,ValueError) else None})
    return results
