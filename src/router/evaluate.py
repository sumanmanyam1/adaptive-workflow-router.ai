"""Deterministic 'underperforming' check (ADR-001 #4)."""
from common.config import MIN_OUTPUT_CHARS


def evaluate(result):
    """Return (usable, reason)."""
    if not isinstance(result, dict):
        return False, "no result returned"
    output = result.get("output")
    if not isinstance(output, str) or not output.strip():
        return False, "empty result"
    if len(output.strip()) < MIN_OUTPUT_CHARS:
        return False, f"result shorter than {MIN_OUTPUT_CHARS} characters"
    return True, "usable result"
