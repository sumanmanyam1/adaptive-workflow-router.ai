"""Central limits and settings. Every cap here is a guardrail (ADR-001, NFR-7..11)."""
import os

REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
MODEL_ID = os.environ.get("MODEL_ID", "us.anthropic.claude-sonnet-4-6")

PATTERNS = ("swarm", "hierarchical", "collaborative")
# Fixed-length fallback chain, ordered from most to least complex. No loops (NFR-10).
FALLBACK_CHAIN = ("collaborative", "hierarchical", "swarm", "direct")
SHAPE_TO_PATTERN = {
    "parallel": "swarm",
    "decomposable": "hierarchical",
    "high_stakes": "collaborative",
}
ALLOWED_FAULTS = FALLBACK_CHAIN  # patterns the demo fault switch may break

# Input guardrail (NFR-12)
MAX_INPUT_CHARS = 2000

# Reliability caps (NFR-7, NFR-8)
RETRY_LIMIT = 2              # attempts per pattern before escalating to the router
SWARM_MAX_SUBTASKS = 4       # swarm fan-out cap
HIER_MAX_STEPS = 3           # hierarchical plan cap
COLLAB_MAX_ROUNDS = 2        # collaborative debate rounds cap

# Cost caps (NFR-11, R4)
CLASSIFY_MAX_TOKENS = 300
PLAN_MAX_TOKENS = 300
WORKER_MAX_TOKENS = 700
FINAL_MAX_TOKENS = 1500

# Evaluation: below this many characters a result counts as "no usable result"
MIN_OUTPUT_CHARS = 20

# Wall-clock budget for the whole fallback chain; after it, jump to "direct"
WORKER_BUDGET_SECONDS = int(os.environ.get("WORKER_BUDGET_SECONDS", "600"))
# Keep this many seconds of the Lambda timeout free to write the final record
WORKER_SAFETY_MARGIN_SECONDS = 120

# Record expiry (CR-2, D-11)
TTL_DAYS = 7


def env_fault_patterns():
    """Chaos switch: comma-separated patterns forced to underperform (env FAULT_PATTERNS)."""
    raw = os.environ.get("FAULT_PATTERNS", "")
    return {p.strip() for p in raw.split(",") if p.strip() in ALLOWED_FAULTS}
