"""R4 / NFR-7..11: caps bind, fallback is bounded, classification cost is bounded."""
import json

import pytest

from common.config import (COLLAB_MAX_ROUNDS, FALLBACK_CHAIN, HIER_MAX_STEPS, RETRY_LIMIT,
                           SWARM_MAX_SUBTASKS)
from patterns import collaborative, hierarchical, swarm
from patterns.base import CapExceeded
from router import classify
from router.engine import route
from router.fallback import fallback_chain


def test_swarm_fan_out_is_capped(fake_llm):
    fake_llm.on(swarm.SPLIT_SYSTEM, json.dumps([f"part {i}" for i in range(10)]))
    out = swarm.run_swarm("task")
    assert out["iterations"] == SWARM_MAX_SUBTASKS
    assert out["capped"] is True
    assert fake_llm.count(swarm.WORKER_SYSTEM) == SWARM_MAX_SUBTASKS


def test_hierarchical_plan_is_capped(fake_llm):
    fake_llm.on(hierarchical.PLAN_SYSTEM, json.dumps([f"step {i}" for i in range(10)]))
    out = hierarchical.run_hierarchical("task")
    assert out["iterations"] == HIER_MAX_STEPS
    assert out["capped"] is True
    assert fake_llm.count(hierarchical.WORKER_SYSTEM) == HIER_MAX_STEPS


def test_collaborative_rounds_are_capped(fake_llm):
    fake_llm.on(collaborative.REVIEWER_SYSTEM, json.dumps({"verdict": "revise", "feedback": "more detail"}))
    with pytest.raises(CapExceeded):
        collaborative.run_collaborative("task")
    assert fake_llm.count(collaborative.REVIEWER_SYSTEM) == COLLAB_MAX_ROUNDS


def test_cap_hit_triggers_escalation_then_fallback(fake_llm):
    """'No usable result within the cap' -> retry limit -> escalate -> fall back."""
    fake_llm.classify_as("high_stakes")
    fake_llm.on(collaborative.REVIEWER_SYSTEM, json.dumps({"verdict": "revise", "feedback": "more"}))
    rec = route("any request")
    assert rec["final_pattern"] == "hierarchical"
    collab = [s for s in rec["pattern_path"] if s["pattern"] == "collaborative"]
    assert [s["event"] for s in collab] == ["underperformed"] * RETRY_LIMIT + ["escalated"]
    assert "within" in collab[0]["reason"]
    assert fake_llm.count(collaborative.REVIEWER_SYSTEM) == COLLAB_MAX_ROUNDS * RETRY_LIMIT


def test_classifier_called_once_per_request(fake_llm):
    fake_llm.classify_as("high_stakes")
    route("any request", ["collaborative", "hierarchical"])
    assert fake_llm.count(classify.SYSTEM) == 1


@pytest.mark.parametrize("start", FALLBACK_CHAIN)
def test_fallback_chain_is_bounded_and_ends_at_direct(start):
    chain = fallback_chain(start)
    assert chain[-1] == "direct"
    assert len(chain) == len(set(chain)) <= len(FALLBACK_CHAIN)


def test_total_attempts_bounded_when_everything_fails(fake_llm):
    fake_llm.classify_as("high_stakes")
    rec = route("any request", list(FALLBACK_CHAIN))
    attempts = [s for s in rec["pattern_path"] if s["event"] == "underperformed"]
    assert len(attempts) == len(FALLBACK_CHAIN) * RETRY_LIMIT
