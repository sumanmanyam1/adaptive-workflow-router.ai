"""The 3 demo requests (D-12). Used by tests, the demo script and the recording."""

DEMO_REQUESTS = {
    "swarm": "Give a one-paragraph summary each of Python, Go, and Rust for backend development.",
    "hierarchical": "Plan a 3-day beginner workshop on AWS Lambda: agenda, exercises, and a final project.",
    "collaborative": (
        "Should a small startup store customer payment data itself or use Stripe? "
        "Weigh security, cost, and compliance."
    ),
}

# Fallback demo: break the chosen pattern; router must fall back to the next one.
FALLBACK_CASE = {
    "request": DEMO_REQUESTS["collaborative"],
    "force_fail": ["collaborative"],
    "expected_chosen": "collaborative",
    "expected_final": "hierarchical",
}
