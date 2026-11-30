"""Collaborative: two peers draft, a reviewer approves or asks for a revision. Capped rounds."""
from common import bedrock
from common.config import COLLAB_MAX_ROUNDS, FINAL_MAX_TOKENS, WORKER_MAX_TOKENS
from common.jsonutil import extract_json
from patterns.base import CapExceeded, PatternError, parallel_map

PEER_A_SYSTEM = (
    "You are Peer A on an expert review panel. Give the strongest, well-reasoned answer. "
    "If reviewer feedback is provided, address it."
)
PEER_B_SYSTEM = (
    "You are Peer B on an expert review panel. Focus on risks, counterarguments and what could go wrong, "
    "then give your answer. If reviewer feedback is provided, address it."
)
REVIEWER_SYSTEM = (
    "You are the reviewer. Compare the two peer answers and check them for errors and missing risks. "
    'Reply with ONLY a JSON object: {"verdict": "approve" or "revise", '
    '"final_answer": "<merged best answer if approve, else empty>", "feedback": "<what to fix if revise>"}. '
    "Approve only if the merged answer is accurate and complete."
)


def run_collaborative(task):
    calls = 0
    feedback = ""
    verdicts = []
    for rnd in range(1, COLLAB_MAX_ROUNDS + 1):
        prompt = f"Request:\n{task}"
        if feedback:
            prompt += f"\n\nReviewer feedback from the last round:\n{feedback}"

        drafts = parallel_map(lambda system: bedrock.converse(system, prompt, max_tokens=WORKER_MAX_TOKENS),
                              [PEER_A_SYSTEM, PEER_B_SYSTEM])
        calls += 2
        a, b = [(v if ok and isinstance(v, str) else "") for ok, v in drafts]
        if not a.strip() and not b.strip():
            raise PatternError(f"collaborative: both peers failed in round {rnd}")

        raw = bedrock.converse(
            REVIEWER_SYSTEM, f"Request:\n{task}\n\nPeer A:\n{a}\n\nPeer B:\n{b}", max_tokens=FINAL_MAX_TOKENS,
            temperature=0.0,
        )
        calls += 1
        try:
            review = extract_json(raw)
            if not isinstance(review, dict):
                raise ValueError("not an object")
        except ValueError:
            review = {"verdict": "revise", "feedback": "Reviewer reply was not valid JSON; answer more clearly."}

        verdict = review.get("verdict")
        verdicts.append(verdict)
        final = review.get("final_answer") or ""
        if verdict == "approve" and isinstance(final, str) and final.strip():
            return {"output": final, "iterations": rnd, "calls": calls, "capped": False,
                    "detail": {"verdicts": verdicts}}
        feedback = review.get("feedback") or "Improve accuracy and completeness."

    raise CapExceeded(f"collaborative: no approved answer within {COLLAB_MAX_ROUNDS} rounds")
