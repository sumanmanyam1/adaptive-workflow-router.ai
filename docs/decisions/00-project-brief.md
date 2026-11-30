# Project Brief: Adaptive Workflow Router

**Date**: 2026-11-30 | **Author**: suman manyam | **Status**: Draft (from spec; pending review)

## Problem

Different requests need different ways of working: some split into parallel pieces, some decompose under a manager, some are high-stakes and need peer review. Users shouldn't have to pick the method. One entry point should choose the agent pattern (swarm, hierarchical, collaborative) at runtime, log why, and fall back to another pattern if the result is weak.

## Target Users

Anyone sending varied free-text requests through an unauthenticated demo web form.

## Success Metrics

- Same entry point routes 3 request types to 3 different patterns
- A rationale is logged for every pattern choice
- A graceful fallback is demonstrated when a pattern underperforms
- All 4 reliability patterns shown (iteration cap, error recovery, guardrails, audit log)
- Automated test: 3 request types -> 3 patterns, plus a forced failure -> fallback
- `cdk deploy` stands up the whole stack
- Score sheet: >=75/100, Gate 1 (reliability) = Y, Gate 2 (invariant proven) = Y

## Scope

### In Scope (MVP)
- Web form (API Gateway HTTP API -> Lambda), async with short poll
- Tools: `classify_task`, `run_swarm`, `run_hierarchical`, `run_collaborative`
- Classify -> select -> execute -> evaluate -> fallback loop
- DynamoDB routing log + results
- Result page showing chosen pattern, rationale, and output
- CDK deploy, README with routing logic, pattern catalog, diagram

### Out of Scope
- SES email output, S3 file trigger, scheduled runs
- Authentication (unauthenticated demo)
- Step Functions orchestration (stretch only)

## Constraints

| Constraint | Value | Flexibility |
|-----------|-------|-------------|
| Budget | Not stated (demo scale) | Open |
| Timeline | 2-3 days build | Fixed |
| Team size | 1 (solo) | Fixed |
| Cloud | AWS, us-east-1 | Fixed |
| Model | Bedrock `us.anthropic.claude-sonnet-4-6` via IAM role, no API key | Fixed |
| IaC | CDK | Fixed |
| Compute / data | Lambda, API Gateway HTTP API, DynamoDB | Fixed |

## Business Model

None. Learning/assessment project (Week 7 mini-project, Infinitra Studio).

## Open Questions

- Budget ceiling for Bedrock usage during demo and tests?
- What counts as "underperforming" (empty result, low evaluator score, cap hit)?
- Fallback order between patterns?

## Next Step

Section 2: Compliance & Data Landscape.
