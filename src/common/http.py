import base64
import json

from common.jsonutil import dumps


def response(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": dumps(body),
    }


def parse_body(event):
    """Return the JSON body as a dict. Raises ValueError on bad JSON."""
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    body = json.loads(raw)
    if not isinstance(body, dict):
        raise ValueError("body must be a JSON object")
    return body
