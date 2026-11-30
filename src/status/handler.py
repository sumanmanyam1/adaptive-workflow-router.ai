"""GET /status/{id}: return the routing record for the page to poll."""
import uuid

from common.http import response
from router.log import Store

_store = None


def get_store():
    global _store
    if _store is None:
        _store = Store()
    return _store


def handler(event, context):
    request_id = (event.get("pathParameters") or {}).get("id", "")
    try:
        uuid.UUID(request_id)
    except ValueError:
        return response(400, {"error": "invalid request id"})
    item = get_store().get(request_id)
    if not item:
        return response(404, {"error": "not found"})
    return response(200, item)
