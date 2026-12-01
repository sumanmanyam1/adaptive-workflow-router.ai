"""Execute -> evaluate -> retry -> escalate -> fall back, along a fixed-length chain."""
import time

from common.config import FALLBACK_CHAIN, RETRY_LIMIT, WORKER_BUDGET_SECONDS
from patterns import collaborative, direct, hierarchical, swarm
from patterns.base import PatternError
from router.evaluate import evaluate
from router.log import audit


def fallback_chain(start):
    """Chain from the chosen pattern to 'direct'. Always <= len(FALLBACK_CHAIN) entries."""
    if start not in FALLBACK_CHAIN:
        raise ValueError(f"unknown pattern {start!r}")
    return list(FALLBACK_CHAIN[FALLBACK_CHAIN.index(start):])


def _executor(pattern):
    # Looked up at call time so tests can replace a pattern.
    return {
        "swarm": swarm.run_swarm,
        "hierarchical": hierarchical.run_hierarchical,
        "collaborative": collaborative.run_collaborative,
        "direct": direct.run_direct,
    }[pattern]


def run_with_fallback(task, start, faults=(), request_id=None, clock=time.monotonic, budget=None):
    budget = WORKER_BUDGET_SECONDS if budget is None else budget
    path = []
    t0 = clock()
    for pattern in fallback_chain(start):
        skipped = False
        for attempt in range(1, RETRY_LIMIT + 1):
            # Checked before every attempt, so a slow first attempt cannot start a second one past the budget.
            if pattern != "direct" and clock() - t0 > budget:
                _record(path, request_id, {"pattern": pattern, "event": "skipped", "reason": "time budget exceeded"})
                skipped = True
                break
            a0 = clock()
            result = None
            try:
                if pattern in faults:
                    # Demo / chaos switch: pattern returns nothing usable.
                    result = {"output": "", "iterations": 0, "calls": 0, "fault_injected": True}
                else:
                    result = _executor(pattern)(task)
                ok, reason = evaluate(result)
            except PatternError as e:
                ok, reason = False, str(e)
            except Exception as e:  # unexpected executor bug -> still a logged fallback, not a crash
                ok, reason = False, f"{type(e).__name__}: {e}"

            step = {
                "pattern": pattern,
                "attempt": attempt,
                "event": "success" if ok else "underperformed",
                "reason": reason,
                "seconds": round(clock() - a0, 2),
            }
            if isinstance(result, dict):
                for key in ("iterations", "calls", "capped", "fault_injected"):
                    if key in result:
                        step[key] = result[key]
            _record(path, request_id, step)
            if ok:
                return {"ok": True, "final_pattern": pattern, "output": result["output"], "path": path}

        if skipped:
            continue
        _record(path, request_id, {
            "pattern": pattern,
            "event": "escalated",
            "reason": f"{RETRY_LIMIT} failed attempts; router falls back to the next pattern",
        })

    return {
        "ok": False,
        "final_pattern": None,
        "output": "",
        "path": path,
        "error": "every pattern in the fallback chain underperformed",
    }


def _record(path, request_id, step):
    path.append(step)
    audit("pattern_step", request_id=request_id, **step)
