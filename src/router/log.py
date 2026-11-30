"""Audit logging (CloudWatch, structured JSON) and the DynamoDB routing record store."""
import json
import os
import time
from datetime import datetime, timezone
from decimal import Decimal

import boto3

from common.config import TTL_DAYS
from common.jsonutil import dumps


def audit(audit_event, /, **fields):
    """One structured line per routing event. Never logs secrets."""
    print(dumps({"audit": audit_event, "ts": now_iso(), **fields}))


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ttl_epoch(now=None):
    return int(now if now is not None else time.time()) + TTL_DAYS * 24 * 3600


class Store:
    def __init__(self, table_name=None):
        self.table = boto3.resource("dynamodb").Table(table_name or os.environ["TABLE_NAME"])

    def put(self, item):
        # DynamoDB needs Decimal instead of float
        self.table.put_item(Item=json.loads(dumps(item), parse_float=Decimal))

    def get(self, request_id):
        return self.table.get_item(Key={"request_id": request_id}).get("Item")
