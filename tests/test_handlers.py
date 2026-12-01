"""Submit / status / UI handlers (front door + poll path)."""
import json
from pathlib import Path

from conftest import FakeStore

from status import handler as status_handler
from submit import handler as submit_handler


class FakeLambda:
    def __init__(self):
        self.invocations = []

    def invoke(self, **kw):
        self.invocations.append(kw)


def _setup_submit(monkeypatch):
    store, lam = FakeStore(), FakeLambda()
    monkeypatch.setattr(submit_handler, "get_store", lambda: store)
    monkeypatch.setattr(submit_handler, "_lambda", lambda: lam)
    monkeypatch.setenv("WORKER_FUNCTION_NAME", "worker-fn")
    return store, lam


def test_submit_accepts_and_starts_worker_async(monkeypatch):
    store, lam = _setup_submit(monkeypatch)
    resp = submit_handler.handler({"body": json.dumps({"request": "hello", "force_fail": ["swarm"]})}, None)
    assert resp["statusCode"] == 202
    rid = json.loads(resp["body"])["request_id"]
    assert store.items[rid]["status"] == "pending"
    assert store.items[rid]["ttl"] > 0
    assert lam.invocations[0]["InvocationType"] == "Event"
    assert json.loads(lam.invocations[0]["Payload"])["force_fail"] == ["swarm"]


def test_submit_rejects_bad_input_without_calling_worker(monkeypatch):
    store, lam = _setup_submit(monkeypatch)
    for body in ["not json", json.dumps({"request": ""}), json.dumps([1, 2])]:
        assert submit_handler.handler({"body": body}, None)["statusCode"] == 400
    assert not store.items and not lam.invocations


def test_status_returns_record_or_404(monkeypatch):
    store = FakeStore()
    rid = "8f14e45f-ceea-4e7a-9f3b-1c2d3e4f5a6b"
    store.put({"request_id": rid, "status": "done"})
    monkeypatch.setattr(status_handler, "get_store", lambda: store)
    ok = status_handler.handler({"pathParameters": {"id": rid}}, None)
    assert ok["statusCode"] == 200 and json.loads(ok["body"])["status"] == "done"
    missing = status_handler.handler({"pathParameters": {"id": "00000000-0000-4000-8000-000000000000"}}, None)
    assert missing["statusCode"] == 404
    assert status_handler.handler({"pathParameters": {"id": "../etc"}}, None)["statusCode"] == 400


def test_page_has_data_notice_and_relative_api_paths():
    """The page is served from S3 + CloudFront (no Lambda), so check the file itself (control CR-1)."""
    html = (Path(__file__).resolve().parent.parent / "src" / "ui" / "index.html").read_text(encoding="utf-8")
    assert "Do not enter personal" in html
    # relative URLs keep working because CloudFront forwards /submit and /status/* to the API
    assert 'fetch("submit"' in html and 'fetch("status/"' in html


def test_submit_returns_503_and_marks_failed_when_worker_cannot_start(monkeypatch):
    store, _ = _setup_submit(monkeypatch)

    class BrokenLambda:
        def invoke(self, **kw):
            raise RuntimeError("TooManyRequestsException")

    monkeypatch.setattr(submit_handler, "_lambda", lambda: BrokenLambda())
    resp = submit_handler.handler({"body": json.dumps({"request": "hello"})}, None)
    assert resp["statusCode"] == 503
    rid = json.loads(resp["body"])["request_id"]
    assert store.items[rid]["status"] == "failed"
    assert "could not start the worker" in store.items[rid]["error"]
    assert [i["status"] for i in store.history] == ["pending", "failed"]
