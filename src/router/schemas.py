"""Tool contracts and the routing record schema (score sheet crit 2, NFR-15)."""
from common.config import ALLOWED_FAULTS, MAX_INPUT_CHARS, PATTERNS, SHAPE_TO_PATTERN, SWARM_MAX_SUBTASKS


class ValidationError(ValueError):
    pass


_TASK_INPUT = {
    "type": "object",
    "required": ["task"],
    "properties": {"task": {"type": "string", "minLength": 1, "maxLength": MAX_INPUT_CHARS}},
}

PATTERN_RESULT = {
    "type": "object",
    "required": ["output", "iterations", "calls"],
    "properties": {
        "output": {"type": "string", "description": "final answer text"},
        "iterations": {"type": "integer", "description": "subtasks / steps / rounds actually run"},
        "calls": {"type": "integer", "description": "model calls made"},
        "capped": {"type": "boolean", "description": "true if the pattern's cap truncated work"},
        "detail": {"type": "object", "description": "pattern-specific trace"},
    },
}

TOOL_SCHEMAS = {
    "classify_task": {
        "input": {
            "type": "object",
            "required": ["request"],
            "properties": {"request": {"type": "string", "minLength": 1, "maxLength": MAX_INPUT_CHARS}},
        },
        "output": {
            "type": "object",
            "required": ["task_shape", "pattern", "rationale", "confidence", "source"],
            "properties": {
                "task_shape": {"enum": list(SHAPE_TO_PATTERN)},
                "pattern": {"enum": list(PATTERNS)},
                "rationale": {"type": "string", "minLength": 10},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "source": {"enum": ["llm", "rule"]},
            },
        },
    },
    "run_swarm": {
        "input": {
            "type": "object",
            "required": ["task"],
            "properties": {
                "task": _TASK_INPUT["properties"]["task"],
                "subtasks": {"type": "array", "items": {"type": "string"}, "maxItems": SWARM_MAX_SUBTASKS},
            },
        },
        "output": PATTERN_RESULT,
    },
    "run_hierarchical": {"input": _TASK_INPUT, "output": PATTERN_RESULT},
    "run_collaborative": {"input": _TASK_INPUT, "output": PATTERN_RESULT},
}

# One record per request in DynamoDB (PK request_id).
ROUTING_RECORD_FIELDS = {
    "request_id": "uuid4 string",
    "status": "pending | running | done | failed",
    "request": "validated request text",
    "force_fail": "patterns the demo fault switch broke for this request",
    "classification": "classify_task output (includes mandatory rationale)",
    "chosen_pattern": "pattern the router selected",
    "final_pattern": "pattern that produced the result (null if failed)",
    "fallback_used": "true if final_pattern != chosen_pattern",
    "pattern_path": "ordered list of attempts / escalations with reasons",
    "result": "final answer text",
    "error": "reason when status is failed",
    "created_at": "ISO-8601 UTC",
    "updated_at": "ISO-8601 UTC",
    "ttl": "epoch seconds; DynamoDB deletes the record after 7 days",
}


def validate_request(body):
    """Input guardrail. Returns (text, force_fail) or raises ValidationError."""
    text = body.get("request")
    if not isinstance(text, str):
        raise ValidationError("'request' must be a string")
    text = text.strip()
    if not text:
        raise ValidationError("'request' must not be empty")
    if len(text) > MAX_INPUT_CHARS:
        raise ValidationError(f"'request' is longer than {MAX_INPUT_CHARS} characters")

    force_fail = body.get("force_fail") or []
    if not isinstance(force_fail, list) or not all(isinstance(p, str) for p in force_fail):
        raise ValidationError("'force_fail' must be a list of pattern names")
    bad = [p for p in force_fail if p not in ALLOWED_FAULTS]
    if bad:
        raise ValidationError(f"unknown pattern(s) in 'force_fail': {bad}")
    return text, sorted(set(force_fail))
