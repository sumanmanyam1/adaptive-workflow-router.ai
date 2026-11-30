# Non-Functional Requirements

**Date**: 2026-11-30 | **Author**: suman manyam | **Status**: Draft
**Source standard**: `mini-project-advanced-09-adaptive-workflow-router.md` (spec) and `mini-project-advanced-09-score-sheet.md` (score sheet)

## Targets

| ID | Requirement | Target | Rationale | Negotiable? |
|----|-------------|--------|-----------|-------------|
| NFR-1 | Availability | Best effort, no uptime SLO | Demo | Yes |
| NFR-2 | Response time (p95) | Result within 60 s of submit; submit call returns a request ID immediately; page polls | Spec: async short poll | Partly |
| NFR-3 | Throughput | Stable under >=5 concurrent requests | Score sheet stretch: load depth | Yes (stretch) |
| NFR-4 | Recovery (RTO) | Redeploy via `cdk deploy` | Stack is fully reproducible | Yes |
| NFR-5 | Data loss (RPO) | Not applicable (demo data, TTL expiry) | CR-2 | Yes |
| NFR-6 | Cost | Under ~$10 total for build, tests and demo | Demo scale | Yes |

## Reliability & Guardrails (from spec Section 4; not negotiable)

| ID | Requirement | Target | Score sheet link |
|----|-------------|--------|------------------|
| NFR-7 | Per-pattern iteration cap | Each pattern has a fixed max iterations; cap binds in tests | Crit 3, R4 |
| NFR-8 | Escalation | Repeated failure in a pattern escalates to the router | Crit 3 |
| NFR-9 | Graceful fallback | Underperforming pattern (no usable result within cap) falls back to a simpler pattern, never an outright failure | Gate 2, R1, R2 |
| NFR-10 | Bounded fallback | Fallback chain has a fixed length and cannot loop | R4 |
| NFR-11 | Bounded classification cost | One `classify_task` call per request, with capped tokens | R4 |
| NFR-12 | Input validation | Reject empty or oversized requests before any Bedrock call | Spec guardrails |
| NFR-13 | Audit log | Per request: classification, chosen pattern, rationale, outcome, fallback path. Rationale is mandatory for every choice | Crit 3, R1 |
| NFR-14 | No unlogged crash | Every failure ends in a logged record and a user-visible status | R2 |
| NFR-15 | Structured routing record | Fixed schema for the routing record and tool inputs | Crit 2 |

## Testing & Delivery

| ID | Requirement | Target | Score sheet link |
|----|-------------|--------|------------------|
| NFR-16 | Automated routing/fallback test | Runnable harness: 3 request types -> 3 patterns asserted, plus a forced underperforming pattern -> fallback asserted | R3, Gate 2 |
| NFR-17 | One-command deploy | `cdk deploy` stands up the whole stack from fresh | Crit 4 |
| NFR-18 | README | Architecture diagram, routing logic, pattern catalog, deploy and demo steps | Crit 5 |
| NFR-19 | Evidence | Routing log showing 3 requests -> 3 patterns + one fallback case; demo recording | Spec submission |

## Scale Expectations

| Timeframe | Users | Requests/sec | Data volume |
|-----------|-------|-------------|-------------|
| Launch | 1-2 (demo) | <1 (peak 5 concurrent in test) | Tiny, TTL expiry |
| 6 months | n/a | n/a | n/a |
| 2 years | n/a | n/a | n/a |

## Security Requirements

- NFR-20: Bedrock accessed only through the Lambda IAM role (least privilege, only the needed model/actions). No API key anywhere.
- NFR-21: No login (demo), with the CR-1 notice on the page.
- NFR-22: No secrets in code or logs.

## Priority Order (when conflicts arise)

1. Correct routing and fallback (the invariant)
2. Low cost
3. Speed

## Open Questions

- Exact iteration caps per pattern (set in Decide).
- Definition of "underperforming" (empty result, evaluator score threshold, or cap hit).
- Fallback order between patterns.

## Next Step

Section 5: Risks & Assumptions.
