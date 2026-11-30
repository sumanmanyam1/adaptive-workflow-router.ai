# ADR-001: Adaptive Router Design (score-sheet aligned)

**Date**: 2026-11-30
**Status**: Accepted
**Deciders**: suman manyam
**Category**: Agent orchestration / architecture
**Reversibility**: Moderate (all within one CDK stack)

## Context

Spec and score sheet require one entry point that routes requests to swarm, hierarchical, or collaborative patterns at runtime, logs a rationale for every choice, and falls back gracefully. Pass needs >=75/100 plus Gate 1 and Gate 2. Build time is about one day; fixed stack is Lambda, Bedrock (`us.anthropic.claude-sonnet-4-6`, us-east-1, IAM), API Gateway HTTP API, DynamoDB, CDK. Traceability: `06-scoresheet-traceability.md`.

## Decision

1. **Async flow**: two Lambdas. `submit` validates input, writes `pending` record, async-invokes `worker`, returns `request_id`. `GET /status/{id}` returns the record; page polls.
2. **Classification**: one Bedrock `converse()` call returning JSON `{task_shape, pattern, rationale, confidence}`, capped tokens. Invalid JSON -> rule-based default, logged.
3. **Executors** (small, capped):
   - Swarm: split into <=4 subtasks, run in parallel threads, one aggregate call.
   - Hierarchical: manager plans <=3 steps, worker per step, manager merges.
   - Collaborative: 2 peer drafts + reviewer; <=2 rounds.
4. **Evaluate**: deterministic checks (empty result, parse error, cap hit, timeout) = underperforming.
5. **Retry + escalation**: each pattern gets a retry limit (2 attempts); after that it escalates to the router.
6. **Fallback chain** (fixed length, no loop): collaborative -> hierarchical -> swarm -> single direct call. Each hop logged with reason.
7. **Top-level handler**: any exception ends in a `failed` record with reason; no unlogged crash.
8. **Data model**: one DynamoDB table, PK `request_id`: status, input, classification, rationale, pattern_path, attempts, result, timestamps, `ttl` (CR-2).
9. **Tests**: live routing test (real classifier, 3 types -> 3 patterns); mocked forced-failure test (fallback fires); cap/chain-length tests; concurrent N>=5 test; per-pattern fault switch (chaos, if time).
10. **Security**: Lambda IAM role limited to `bedrock:InvokeModel*` on the model/inference profile and the one table; no API key.

## Options Considered

### Option 1: Two Lambdas + DynamoDB poll (chosen)
- Pros: fast to build; no extra services; meets async spec
- Cons: orchestration logic lives in code, not a visual workflow

### Option 2: Step Functions orchestration
- Pros: +4 stretch points; native Retry/Catch
- Cons: more CDK and time than available

### Option 3: LLM-judge evaluation
- Pros: richer quality check
- Cons: extra cost, non-deterministic, harder to test

## Consequences

### Positive
- Every score sheet line has a matching element and evidence
- Deterministic fallback tests

### Negative
- Deterministic checks will not catch a "plausible but poor" answer
- No Step Functions stretch points

### Follow-up Actions
- [ ] Save routing log (3 types + 1 fallback) as evidence (suman)
- [ ] Record demo (suman)
- [ ] README Q&A section covering oral check (suman)

## Review Trigger

Time left after baseline passes -> consider Step Functions or LLM judge.

---

## Plain-Language Summary

**What we decided**: One AI call picks the method, small capped methods do the work, and a fixed backup chain catches failures.
**What this means for the product**: Every request gets an answer or a clear, logged failure.
**What this costs**: A few cents of Bedrock calls per request.
**What we're giving up**: Step Functions bonus points and smart quality scoring.
**What would trigger a change**: Spare time after the baseline works.
