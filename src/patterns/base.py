from concurrent.futures import ThreadPoolExecutor

from common.jsonutil import extract_json


class PatternError(Exception):
    """A pattern could not produce a usable result."""


class CapExceeded(PatternError):
    """A pattern hit its iteration cap without a usable result."""


def parallel_map(fn, items):
    """Run fn over items in threads. Returns [(ok, value_or_error), ...] in order."""
    if not items:
        return []

    def safe(item):
        try:
            return True, fn(item)
        except Exception as e:
            return False, e

    with ThreadPoolExecutor(max_workers=len(items)) as pool:
        return list(pool.map(safe, items))


def parse_string_list(raw, what):
    try:
        items = extract_json(raw)
    except ValueError as e:
        raise PatternError(f"{what}: reply was not a JSON list ({e})") from e
    if not isinstance(items, list):
        raise PatternError(f"{what}: reply was not a JSON list")
    items = [s.strip() for s in items if isinstance(s, str) and s.strip()]
    if not items:
        raise PatternError(f"{what}: empty list")
    return items
