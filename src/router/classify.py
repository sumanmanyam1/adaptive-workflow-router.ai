"""classify_task: one capped Bedrock call decides task shape -> pattern, with a mandatory rationale."""
import re

from common import bedrock
from common.config import CLASSIFY_MAX_TOKENS, SHAPE_TO_PATTERN
from common.jsonutil import extract_json

SYSTEM = """You are a task router. Classify the user's request into exactly one task shape:

- "parallel": the request has several independent parts that can be done at the same time with no dependency between them (for example: summarize each of several items, describe several options one by one).
- "decomposable": the request is one goal that needs ordered, dependent steps a manager should plan and hand to workers (for example: plan, design or build a multi-part deliverable).
- "high_stakes": the request is a decision or judgment where a mistake is costly (security, money, legal, health, compliance trade-offs) and needs debate and peer review.

Mapping: parallel -> swarm, decomposable -> hierarchical, high_stakes -> collaborative.

Examples:
Request: "Translate these three sentences into French, German and Spanish." -> {"task_shape": "parallel", "pattern": "swarm", "rationale": "Three independent translations with no dependency between them.", "confidence": 0.9}
Request: "Design a database schema, then write the migration and seed data for a blog." -> {"task_shape": "decomposable", "pattern": "hierarchical", "rationale": "One deliverable built in dependent steps: schema first, then migration, then seed data.", "confidence": 0.85}
Request: "Is it safe for our clinic to email patient lab results?" -> {"task_shape": "high_stakes", "pattern": "collaborative", "rationale": "Health-data privacy decision where an error has legal consequences; needs review.", "confidence": 0.9}

Reply with ONLY one JSON object:
{"task_shape": "...", "pattern": "...", "rationale": "<one or two sentences citing features of THIS request>", "confidence": <0.0-1.0>}"""

_HIGH_STAKES = ["should", "risk", "risks", "security", "legal", "compliance", "medical", "health",
                "payment", "payments", "finance", "financial", "invest", "investment", "decide", "safe", "safety"]
_PARALLEL = ["each", "every", "for all", "list of", "one by one", "respectively"]


def classify_task(request):
    """Return {task_shape, pattern, rationale, confidence, source}. Exactly one model call."""
    try:
        raw = bedrock.converse(SYSTEM, request, max_tokens=CLASSIFY_MAX_TOKENS, temperature=0.0)
    except Exception as e:  # error recovery: model unavailable -> rule-based default
        return rule_based(request, f"classifier call failed ({type(e).__name__})")
    try:
        return parse_classification(raw)
    except ValueError as e:
        return rule_based(request, f"classifier output invalid ({e})")


def parse_classification(raw):
    obj = extract_json(raw)
    if not isinstance(obj, dict):
        raise ValueError("not a JSON object")
    shape = obj.get("task_shape")
    if shape not in SHAPE_TO_PATTERN:
        raise ValueError(f"unknown task_shape {shape!r}")
    rationale = obj.get("rationale")
    if not isinstance(rationale, str) or len(rationale.strip()) < 10:
        raise ValueError("missing rationale")
    try:
        confidence = float(obj.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5
    pattern = SHAPE_TO_PATTERN[shape]
    rationale = rationale.strip()
    if obj.get("pattern") != pattern:
        rationale += f" (model said pattern={obj.get('pattern')!r}; corrected to match task_shape)"
    return {
        "task_shape": shape,
        "pattern": pattern,
        "rationale": rationale,
        "confidence": min(max(confidence, 0.0), 1.0),
        "source": "llm",
    }


def rule_based(request, reason):
    """Deterministic keyword fallback so a rationale is always produced."""
    text = request.lower()
    high = [k for k in _HIGH_STAKES if re.search(rf"\b{re.escape(k)}\b", text)]
    par = [k for k in _PARALLEL if re.search(rf"\b{re.escape(k)}\b", text)]
    if high:
        shape, why = "high_stakes", f"high-stakes keywords matched {high[:3]}"
    elif par:
        shape, why = "parallel", f"parallel keywords matched {par[:3]}"
    else:
        shape, why = "decomposable", "no parallel or high-stakes keywords; default to manager decomposition"
    pattern = SHAPE_TO_PATTERN[shape]
    return {
        "task_shape": shape,
        "pattern": pattern,
        "rationale": f"Rule-based default because {reason}: {why} -> {pattern}.",
        "confidence": 0.3,
        "source": "rule",
    }
