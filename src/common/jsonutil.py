import json
from decimal import Decimal


def extract_json(text):
    """Parse the first JSON object or array in a model reply (tolerates ```json fences)."""
    if not isinstance(text, str):
        raise ValueError("reply is not text")
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        raise ValueError("no JSON found in reply")
    obj, _ = json.JSONDecoder().raw_decode(text[min(starts):])
    return obj


def _default(o):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    if isinstance(o, set):
        return sorted(o)
    return str(o)


def dumps(obj):
    return json.dumps(obj, default=_default)
