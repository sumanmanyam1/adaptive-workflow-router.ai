import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from common import bedrock  # noqa: E402
from patterns import collaborative, direct, hierarchical, swarm  # noqa: E402
from router import classify  # noqa: E402

LONG = "This is a sufficiently long model answer for testing."


def classification_json(shape, pattern=None, rationale="Because the request has this shape."):
    pattern = pattern or {"parallel": "swarm", "decomposable": "hierarchical", "high_stakes": "collaborative"}[shape]
    return json.dumps({"task_shape": shape, "pattern": pattern, "rationale": rationale, "confidence": 0.9})


class FakeLLM:
    """Scripted stand-in for bedrock.converse, keyed by system prompt."""

    def __init__(self):
        self.calls = []
        self._lock = threading.Lock()
        self.handlers = {
            classify.SYSTEM: classification_json("high_stakes"),
            swarm.SPLIT_SYSTEM: '["part a", "part b"]',
            swarm.WORKER_SYSTEM: LONG,
            swarm.AGGREGATE_SYSTEM: "Aggregated swarm answer. " + LONG,
            hierarchical.PLAN_SYSTEM: '["step one", "step two"]',
            hierarchical.WORKER_SYSTEM: LONG,
            hierarchical.MERGE_SYSTEM: "Merged hierarchical answer. " + LONG,
            collaborative.PEER_A_SYSTEM: "Peer A view. " + LONG,
            collaborative.PEER_B_SYSTEM: "Peer B view. " + LONG,
            collaborative.REVIEWER_SYSTEM: json.dumps(
                {"verdict": "approve", "final_answer": "Reviewed answer. " + LONG, "feedback": ""}),
            direct.SYSTEM: "Direct answer. " + LONG,
        }

    def on(self, system, reply):
        self.handlers[system] = reply

    def classify_as(self, shape):
        self.on(classify.SYSTEM, classification_json(shape))

    def count(self, system):
        return sum(1 for s, _ in self.calls if s == system)

    def __call__(self, system, prompt, max_tokens, temperature=0.2):
        with self._lock:
            self.calls.append((system, prompt))
        reply = self.handlers.get(system)
        if reply is None:
            raise AssertionError(f"unexpected system prompt: {system[:60]}")
        if isinstance(reply, Exception):
            raise reply
        return reply(prompt) if callable(reply) else reply


@pytest.fixture
def fake_llm(monkeypatch):
    fake = FakeLLM()
    monkeypatch.setattr(bedrock, "converse", fake)
    monkeypatch.delenv("FAULT_PATTERNS", raising=False)
    return fake


class FakeStore:
    def __init__(self):
        self.items = {}
        self.history = []

    def put(self, item):
        self.items[item["request_id"]] = item
        self.history.append(item)

    def get(self, request_id):
        return self.items.get(request_id)
