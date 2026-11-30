"""POST /submit: validate input, save a pending record, start the worker asynchronously."""
import json
import os
import uuid

import boto3

from common.http import parse_body, response
from router.log import Store, audit, now_iso, ttl_epoch
from router.schemas import ValidationError, validate_request

_store = None
_lambda_client = None


def get_store():
    global _store
    if _store is None:
        _store = Store()
    return _store


def _lambda():
    global _lambda_client
    if _lambda_client is None:
        _lambda_client = boto3.client("lambda")
    return _lambda_client


def handler(event, context):
    try:
        body = parse_body(event)
        text, force_fail = validate_request(body)
    except (ValueError, ValidationError) as e:
        audit("input_rejected", reason=str(e))
        return response(400, {"error": str(e)})

    request_id = str(uuid.uuid4())
    created = now_iso()
    get_store().put({
        "request_id": request_id,
        "status": "pending",
        "request": text,
        "force_fail": force_fail,
        "created_at": created,
        "updated_at": created,
        "ttl": ttl_epoch(),
    })
    _lambda().invoke(
        FunctionName=os.environ["WORKER_FUNCTION_NAME"],
        InvocationType="Event",
        Payload=json.dumps({
            "request_id": request_id, "request": text, "force_fail": force_fail, "created_at": created,
        }).encode("utf-8"),
    )
    audit("request_accepted", request_id=request_id, force_fail=force_fail, chars=len(text))
    return response(202, {"request_id": request_id, "status": "pending"})
