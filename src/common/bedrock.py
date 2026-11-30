"""Thin wrapper over Bedrock converse(). Auth comes from the Lambda IAM role; no API key."""
import threading

import boto3
from botocore.config import Config

from common import config

_client = None
_lock = threading.Lock()


def _get_client():
    global _client
    with _lock:
        if _client is None:
            _client = boto3.client(
                "bedrock-runtime",
                region_name=config.REGION,
                config=Config(retries={"max_attempts": 3, "mode": "adaptive"}, read_timeout=120),
            )
    return _client


def converse(system, prompt, max_tokens, temperature=0.2):
    """Single-turn call. Returns the model's text reply."""
    resp = _get_client().converse(
        modelId=config.MODEL_ID,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": temperature},
    )
    parts = resp["output"]["message"]["content"]
    return "".join(p.get("text", "") for p in parts).strip()
