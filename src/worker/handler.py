"""Async worker: runs the router and always writes a final record (no unlogged crash, R2)."""
from common.config import WORKER_BUDGET_SECONDS, WORKER_SAFETY_MARGIN_SECONDS
from router.engine import route
from router.log import Store, audit, now_iso, ttl_epoch

_store = None


def time_budget(context):
    """Seconds the router may spend: the configured budget, but never more than the time Lambda has left
    minus a safety margin, so there is always time to write the final record."""
    get_left = getattr(context, "get_remaining_time_in_millis", None)
    if get_left is None:
        return WORKER_BUDGET_SECONDS
    return max(0, min(WORKER_BUDGET_SECONDS, get_left() / 1000 - WORKER_SAFETY_MARGIN_SECONDS))


def get_store():
    global _store
    if _store is None:
        _store = Store()
    return _store


def handler(event, context):
    request_id = event["request_id"]
    store = get_store()
    base = {
        "request_id": request_id,
        "request": event.get("request", ""),
        "force_fail": event.get("force_fail") or [],
        "created_at": event.get("created_at") or now_iso(),
        "ttl": ttl_epoch(),
    }
    try:
        store.put({**base, "status": "running", "updated_at": now_iso()})
        outcome = route(event["request"], base["force_fail"], request_id=request_id,
                        budget_seconds=time_budget(context))
        item = {**base, **outcome, "updated_at": now_iso()}
    except Exception as e:  # top-level handler: any crash becomes a logged 'failed' record
        audit("worker_crash", request_id=request_id, error=f"{type(e).__name__}: {e}")
        item = {**base, "status": "failed", "error": f"unexpected error: {type(e).__name__}: {e}",
                "updated_at": now_iso()}

    store.put(item)
    audit("request_finished", request_id=request_id, status=item["status"],
          chosen_pattern=item.get("chosen_pattern"), final_pattern=item.get("final_pattern"),
          fallback_used=item.get("fallback_used"))
    return {"request_id": request_id, "status": item["status"]}
