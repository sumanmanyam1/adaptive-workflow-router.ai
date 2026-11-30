"""classify_task contract + input guardrail (crit 1, crit 2, NFR-12)."""
import pytest
from conftest import classification_json
from demo_requests import DEMO_REQUESTS

from router import classify
from router.classify import classify_task, rule_based
from router.schemas import ValidationError, validate_request


@pytest.mark.parametrize("shape,pattern", [
    ("parallel", "swarm"), ("decomposable", "hierarchical"), ("high_stakes", "collaborative"),
])
def test_valid_reply_maps_shape_to_pattern(fake_llm, shape, pattern):
    fake_llm.classify_as(shape)
    out = classify_task("anything")
    assert out["pattern"] == pattern
    assert out["source"] == "llm"
    assert len(out["rationale"]) >= 10


def test_one_capped_model_call_per_classification(fake_llm):
    classify_task("anything")
    assert fake_llm.count(classify.SYSTEM) == 1
    assert len(fake_llm.calls) == 1


def test_fenced_json_is_parsed(fake_llm):
    fake_llm.on(classify.SYSTEM, "```json\n" + classification_json("parallel") + "\n```")
    assert classify_task("x")["pattern"] == "swarm"


@pytest.mark.parametrize("reply", [
    "not json at all",
    '{"task_shape": "weird", "rationale": "long enough rationale"}',
    '{"task_shape": "parallel", "rationale": ""}',
    '["a", "list"]',
])
def test_bad_reply_falls_back_to_rule_with_rationale(fake_llm, reply):
    fake_llm.on(classify.SYSTEM, reply)
    out = classify_task(DEMO_REQUESTS["swarm"])
    assert out["source"] == "rule"
    assert out["rationale"].startswith("Rule-based default")
    assert out["pattern"] == "swarm"


def test_model_error_falls_back_to_rule(fake_llm):
    fake_llm.on(classify.SYSTEM, RuntimeError("throttled"))
    out = classify_task(DEMO_REQUESTS["collaborative"])
    assert out["source"] == "rule"
    assert out["pattern"] == "collaborative"


def test_pattern_mismatch_is_corrected_and_noted(fake_llm):
    fake_llm.on(classify.SYSTEM, classification_json("parallel", pattern="collaborative"))
    out = classify_task("x")
    assert out["pattern"] == "swarm"
    assert "corrected" in out["rationale"]


@pytest.mark.parametrize("expected", ["swarm", "hierarchical", "collaborative"])
def test_rule_based_routes_demo_requests(expected):
    assert rule_based(DEMO_REQUESTS[expected], "test")["pattern"] == expected


@pytest.mark.parametrize("body", [
    {}, {"request": ""}, {"request": "   "}, {"request": 42}, {"request": "x" * 2001},
    {"request": "ok", "force_fail": "swarm"}, {"request": "ok", "force_fail": ["nope"]},
])
def test_input_guardrail_rejects_bad_input(body):
    with pytest.raises(ValidationError):
        validate_request(body)


def test_input_guardrail_accepts_good_input():
    assert validate_request({"request": "  hello  ", "force_fail": ["swarm", "swarm"]}) == ("hello", ["swarm"])
