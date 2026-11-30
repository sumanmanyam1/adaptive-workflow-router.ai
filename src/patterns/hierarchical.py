"""Hierarchical: manager plans ordered steps, workers execute them in order, manager merges."""
from common import bedrock
from common.config import FINAL_MAX_TOKENS, HIER_MAX_STEPS, PLAN_MAX_TOKENS, WORKER_MAX_TOKENS
from patterns.base import PatternError, parse_string_list

PLAN_SYSTEM = (
    "You are a manager. Break the request into ordered steps where later steps build on earlier ones. "
    f"Reply with ONLY a JSON array of short step descriptions, at most {HIER_MAX_STEPS} items."
)
WORKER_SYSTEM = "You are a worker executing one step of a manager's plan. Use earlier step results when relevant. Be concise."
MERGE_SYSTEM = "You are the manager. Merge the step results into one complete final answer to the original request."


def run_hierarchical(task):
    steps = parse_string_list(
        bedrock.converse(PLAN_SYSTEM, task, max_tokens=PLAN_MAX_TOKENS, temperature=0.0), "hierarchical plan"
    )
    calls = 1
    capped = len(steps) > HIER_MAX_STEPS
    steps = steps[:HIER_MAX_STEPS]  # cap binds here

    results = []
    for i, step in enumerate(steps, 1):
        earlier = "\n\n".join(f"Step {j}: {s}\nResult: {r}" for j, (s, r) in enumerate(results, 1)) or "(none)"
        try:
            out = bedrock.converse(
                WORKER_SYSTEM,
                f"Original request:\n{task}\n\nEarlier steps:\n{earlier}\n\nYour step ({i}/{len(steps)}):\n{step}",
                max_tokens=WORKER_MAX_TOKENS,
            )
        except Exception as e:
            raise PatternError(f"hierarchical: step {i} failed ({type(e).__name__})") from e
        calls += 1
        if not out.strip():
            raise PatternError(f"hierarchical: step {i} returned nothing")
        results.append((step, out))

    joined = "\n\n".join(f"Step {j}: {s}\nResult: {r}" for j, (s, r) in enumerate(results, 1))
    final = bedrock.converse(MERGE_SYSTEM, f"Original request:\n{task}\n\nStep results:\n{joined}", max_tokens=FINAL_MAX_TOKENS)
    calls += 1
    return {"output": final, "iterations": len(steps), "calls": calls, "capped": capped, "detail": {"steps": steps}}
