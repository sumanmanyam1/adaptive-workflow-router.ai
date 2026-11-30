"""Gate 2 / R3 (live): the REAL classifier routes 3 request types to 3 patterns.

Run:  RUN_LIVE=1 pytest -m live tests/test_routing_live.py -s
Needs AWS credentials with Bedrock access to us.anthropic.claude-sonnet-4-6 in us-east-1.
"""
import os

import pytest
from demo_requests import DEMO_REQUESTS

from router.classify import classify_task

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("RUN_LIVE") != "1", reason="set RUN_LIVE=1 to call Bedrock"),
]


@pytest.mark.parametrize("expected", ["swarm", "hierarchical", "collaborative"])
def test_real_classifier_routes_demo_request(expected):
    out = classify_task(DEMO_REQUESTS[expected])
    print(f"\n{expected}: {out}")
    assert out["source"] == "llm", f"classifier fell back to rules: {out['rationale']}"
    assert out["pattern"] == expected
    assert len(out["rationale"]) >= 10


def test_three_types_give_three_distinct_patterns():
    patterns = {classify_task(text)["pattern"] for text in DEMO_REQUESTS.values()}
    assert patterns == {"swarm", "hierarchical", "collaborative"}
