"""Stretch, load depth (live): routing stays stable under N>=5 concurrent requests.

Run:  API_URL=https://<id>.execute-api.us-east-1.amazonaws.com/ pytest -m live tests/test_concurrency.py -s
"""
import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from demo_requests import DEMO_REQUESTS

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("API_URL"), reason="set API_URL to the deployed API"),
]

N = 6


def test_concurrent_requests_all_finish_with_rationale():
    from run_demo import run_case

    api = os.environ["API_URL"]
    cases = [list(DEMO_REQUESTS.items())[i % 3] for i in range(N)]
    with ThreadPoolExecutor(max_workers=N) as pool:
        records = list(pool.map(lambda c: run_case(api, c[1], []), cases))

    for (expected, _), rec in zip(cases, records):
        assert rec["status"] == "done", rec.get("error")
        assert rec["classification"]["rationale"]
        assert rec["chosen_pattern"] == expected
