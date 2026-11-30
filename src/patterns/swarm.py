"""Swarm: fan out independent subtasks to parallel workers, then aggregate."""
from common import bedrock
from common.config import FINAL_MAX_TOKENS, PLAN_MAX_TOKENS, SWARM_MAX_SUBTASKS, WORKER_MAX_TOKENS
from patterns.base import PatternError, parallel_map, parse_string_list

SPLIT_SYSTEM = (
    "You split a request into independent subtasks that can run in parallel with no dependency on each other. "
    f"Reply with ONLY a JSON array of short strings, at most {SWARM_MAX_SUBTASKS} items."
)
WORKER_SYSTEM = "You are one worker in a parallel swarm. Complete ONLY your assigned subtask, concisely and accurately."
AGGREGATE_SYSTEM = (
    "You combine the outputs of parallel workers into one coherent final answer to the original request. "
    "Do not add unrelated content."
)


def run_swarm(task, subtasks=None):
    calls = 0
    if subtasks is None:
        subtasks = parse_string_list(
            bedrock.converse(SPLIT_SYSTEM, task, max_tokens=PLAN_MAX_TOKENS, temperature=0.0), "swarm split"
        )
        calls += 1
    capped = len(subtasks) > SWARM_MAX_SUBTASKS
    subtasks = subtasks[:SWARM_MAX_SUBTASKS]  # cap binds here

    def work(subtask):
        return bedrock.converse(
            WORKER_SYSTEM, f"Original request:\n{task}\n\nYour subtask:\n{subtask}", max_tokens=WORKER_MAX_TOKENS
        )

    outcomes = parallel_map(work, subtasks)
    calls += len(subtasks)
    done = [(s, v) for s, (ok, v) in zip(subtasks, outcomes) if ok and isinstance(v, str) and v.strip()]
    if not done:
        raise PatternError("swarm: every worker failed")

    joined = "\n\n".join(f"### Subtask: {s}\n{v}" for s, v in done)
    final = bedrock.converse(
        AGGREGATE_SYSTEM, f"Original request:\n{task}\n\nWorker outputs:\n{joined}", max_tokens=FINAL_MAX_TOKENS
    )
    calls += 1
    return {
        "output": final,
        "iterations": len(subtasks),
        "calls": calls,
        "capped": capped,
        "detail": {"subtasks": subtasks, "failed_workers": len(subtasks) - len(done)},
    }
