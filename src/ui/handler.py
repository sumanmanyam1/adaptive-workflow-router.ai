"""GET /: serve the single-page UI from the same origin as the API (no CORS, no S3)."""
from pathlib import Path

_HTML = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")


def handler(event, context):
    return {"statusCode": 200, "headers": {"content-type": "text/html; charset=utf-8"}, "body": _HTML}
