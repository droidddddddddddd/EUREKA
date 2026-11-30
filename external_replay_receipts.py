"""Operator-managed HMAC receipt authentication; not proof of reviewer independence."""
import hashlib
import hmac
import json
import re
from external_axiom_audit import assess_replay

def canonical(payload):
    return json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()

def authenticate(original,payload,signature,reviewer,key,compiler_key):
    if not isinstance(key,bytes) or len(key)<32 or key==compiler_key:
        raise ValueError("Separate reviewer credential required")
    if not isinstance(reviewer,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",reviewer):
        raise ValueError("Invalid reviewer")
    if not isinstance(payload,dict) or set(payload)!={"reviewer","original_sha256","theorem","replay"}:
        raise ValueError("Invalid envelope")
    if payload["reviewer"]!=reviewer or payload["original_sha256"]!=hashlib.sha256(canonical(original)).hexdigest():
        raise ValueError("Receipt identity mismatch")
    body=canonical(payload)
    if len(body)>400000 or not isinstance(signature,str) or not hmac.compare_digest(hmac.new(key,body,hashlib.sha256).hexdigest(),signature):
        raise ValueError("Invalid receipt signature or size")
    result=assess_replay(original,payload["replay"],payload["theorem"])
    return {**result,"reviewer":reviewer,"receipt_sha256":hashlib.sha256(body).hexdigest(),
            "reviewer_credential_authenticated":True}
