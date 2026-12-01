"""Router: classify -> select -> execute -> evaluate -> fallback (score sheet crit 1)."""
from common.config import env_fault_patterns
from router.classify import classify_task, rule_based
from router.fallback import run_with_fallback
from router.log import audit


def route(task, force_fail=(), request_id=None, budget_seconds=None):
    faults = set(force_fail) | env_fault_patterns()

    classification = classify_task(task)
    if not classification.get("rationale"):  # invariant: no choice without a rationale
        classification = rule_based(task, "classification had no rationale")
    chosen = classification["pattern"]
    audit("classified", request_id=request_id, **classification)

    run = run_with_fallback(task, chosen, faults, request_id=request_id, budget=budget_seconds)
    return {
        "status": "done" if run["ok"] else "failed",
        "classification": classification,
        "chosen_pattern": chosen,
        "final_pattern": run["final_pattern"],
        "fallback_used": run["final_pattern"] != chosen,
        "pattern_path": run["path"],
        "result": run["output"],
        "error": run.get("error"),
        "faults_injected": sorted(faults),
    }
