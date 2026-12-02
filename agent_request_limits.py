"""Bound agent API request bodies, including terminated WSGI streams."""
from flask import request,jsonify

LIMIT=24000

def enforce():
    request.max_content_length=LIMIT+1
    if (request.content_length or 0)>LIMIT:
        return jsonify(error="Payload too large"),413
    if request.environ.get("wsgi.input_terminated"):
        if len(request.get_data(cache=True))>LIMIT:
            return jsonify(error="Payload too large"),413
    request.max_content_length=LIMIT
