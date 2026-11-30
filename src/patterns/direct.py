"""Direct: one model call. Last, simplest step of the fallback chain."""
from common import bedrock
from common.config import FINAL_MAX_TOKENS

SYSTEM = "Answer the user's request directly, accurately and concisely."


def run_direct(task):
    return {"output": bedrock.converse(SYSTEM, task, max_tokens=FINAL_MAX_TOKENS), "iterations": 1, "calls": 1,
            "capped": False}
