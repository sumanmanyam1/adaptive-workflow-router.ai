"""Gate 2 / R2 / R3: forced underperformance -> graceful, logged fallback; never an unlogged crash."""
import pytest
from conftest import FakeStore
from demo_requests import FALLBACK_CASE

from common.config import FALLBACK_CHAIN, RETRY_LIMIT
from patterns import hierarchical
from router.engine import route
from router.fallback import run_with_fallback
from worker import handler as worker_handler


def _events(record, event):
    return [s for s in record["pattern_path"] if s["event"] == event]


def test_forced_failure_falls_back_gracefully(fake_llm):
    fake_llm.classify_as("high_stakes")
    rec = route(FALLBACK_CASE["request"], FALLBACK_CASE["force_fail"])

    assert rec["status"] == "done"
    assert rec["chosen_pattern"] == FALLBACK_CASE["expected_chosen"]
    assert rec["final_pattern"] == FALLBACK_CASE["expected_final"]
    assert rec["fallback_used"] is True
    assert rec["classification"]["rationale"]
    events = [(s["pattern"], s["event"]) for s in rec["pattern_path"]]
    assert events == [("collaborative", "underperformed")] * RETRY_LIMIT + [
        ("collaborative", "escalated"), ("hierarchical", "success")]
    assert all(s["reason"] for s in rec["pattern_path"])


@pytest.mark.parametrize("shape,chosen,expected_final", [
    ("high_stakes", "collaborative", "hierarchical"),
    ("decomposable", "hierarchical", "swarm"),
    ("parallel", "swarm", "direct"),
])
def test_fault_at_every_pattern_still_answers(fake_llm, shape, chosen, expected_final):
    """Chaos depth: a fault injected at each pattern still yields a result."""
    fake_llm.classify_as(shape)
    rec = route("any request", [chosen])
    assert rec["chosen_pattern"] == chosen
    assert rec["final_pattern"] == expected_final
    assert rec["status"] == "done"


def test_env_fault_switch(fake_llm, monkeypatch):
    monkeypatch.setenv("FAULT_PATTERNS", "hierarchical")
    fake_llm.classify_as("decomposable")
    rec = route("any request")
    assert rec["final_pattern"] == "swarm"
    assert rec["faults_injected"] == ["hierarchical"]


def test_executor_exception_falls_back(fake_llm, monkeypatch):
    def boom(task):
        raise RuntimeError("bug in executor")
    monkeypatch.setattr(hierarchical, "run_hierarchical", boom)
    fake_llm.classify_as("decomposable")
    rec = route("any request")
    assert rec["final_pattern"] == "swarm"
    assert "RuntimeError" in rec["pattern_path"][0]["reason"]


def test_model_errors_fall_back(fake_llm):
    fake_llm.on(hierarchical.PLAN_SYSTEM, RuntimeError("ThrottlingException"))
    fake_llm.classify_as("decomposable")
    assert route("any request")["final_pattern"] == "swarm"


def test_all_patterns_fail_ends_as_logged_failure_not_crash(fake_llm):
    fake_llm.classify_as("high_stakes")
    rec = route("any request", list(FALLBACK_CHAIN))
    assert rec["status"] == "failed"
    assert rec["final_pattern"] is None
    assert rec["error"]
    assert len(_events(rec, "escalated")) == len(FALLBACK_CHAIN)


def test_time_budget_skips_to_direct(fake_llm):
    ticks = iter(range(0, 100000, 1000))
    out = run_with_fallback("task", "collaborative", clock=lambda: next(ticks))
    assert out["final_pattern"] == "direct"
    assert [s["event"] for s in out["path"]][:1] == ["skipped"]


def test_worker_writes_failed_record_on_unexpected_crash(monkeypatch):
    store = FakeStore()
    monkeypatch.setattr(worker_handler, "get_store", lambda: store)

    def crash(*a, **k):
        raise KeyError("unexpected")
    monkeypatch.setattr(worker_handler, "route", crash)

    out = worker_handler.handler({"request_id": "r1", "request": "hello"}, None)
    assert out["status"] == "failed"
    final = store.items["r1"]
    assert final["status"] == "failed" and "KeyError" in final["error"]
    assert final["ttl"] > 0
    assert [i["status"] for i in store.history] == ["running", "failed"]


def test_worker_writes_full_routing_record(fake_llm, monkeypatch):
    store = FakeStore()
    monkeypatch.setattr(worker_handler, "get_store", lambda: store)
    fake_llm.classify_as("parallel")
    worker_handler.handler({"request_id": "r2", "request": "hello", "force_fail": []}, None)
    rec = store.items["r2"]
    for field in ("status", "classification", "chosen_pattern", "final_pattern", "fallback_used",
                  "pattern_path", "result", "created_at", "updated_at", "ttl"):
        assert field in rec
    assert rec["status"] == "done" and rec["chosen_pattern"] == "swarm"
