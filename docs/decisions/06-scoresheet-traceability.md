# Score Sheet Traceability: ADV09 Adaptive Workflow Router

**Date**: 2026-11-30 | **Author**: suman manyam | **Status**: Accepted
**Source**: `mini-project-advanced-09-score-sheet.md`
**Pass rule**: >=75/100 baseline AND Gate 1 = Y AND Gate 2 = Y

Every score sheet line maps to a design element (ADR-001) and the evidence that proves it.

## Gates (any N = fail)

| Gate | Design element | Evidence |
|------|----------------|----------|
| G1 Reliability: >=3 of 4 Day-4 patterns present and working | All 4 built: per-pattern iteration cap, error recovery (fallback), guardrails (input validation + mandatory rationale), audit log | Unit tests per pattern; routing log entries |
| G2 Invariant proven by run/test | Live routing test (real classifier): 3 request types -> 3 patterns. Forced-failure test: fallback fires | `tests/` harness output; saved routing log |

## Part A: Core (55)

| # | Criterion | Design element | Evidence |
|---|-----------|----------------|----------|
| 1 | Router design (15) | `classify_task` -> select -> execute -> evaluate -> fallback, at runtime | Code + README routing section |
| 2 | Tools & data contracts (10) | `classify_task`, `run_swarm`, `run_hierarchical`, `run_collaborative` with JSON input/output schemas; one structured routing record per request | Schema module + README |
| 3 | Day-4 reliability (15) | Per-pattern iteration cap + retry limit; repeated fail escalates to router; fallback to simpler pattern; pattern + rationale logged; audit record per request | Cap/escalation tests; routing log |
| 4 | CDK deploy (10) | Single `cdk deploy`; Bedrock via Lambda IAM role; no API key | Fresh deploy in demo |
| 5 | README + diagram (5) | Architecture diagram, routing logic, pattern catalog, deploy + demo steps | README.md |

## Part B: Resilience (45)

| # | Criterion | Design element | Evidence |
|---|-----------|----------------|----------|
| R1 | Invariant under stress (15) | One entry point; 3 types -> 3 patterns with logged rationale; fallback shown | Routing log + recording |
| R2 | Failure handling (12) | Underperforming -> fallback; repeated fail escalates; top-level handler always writes final `done`/`failed` record | Forced-failure test; log shows no unlogged crash |
| R3 | Automated routing/fallback test (10) | Runnable harness: 3 types assert 3 patterns + forced underperformance asserts fallback | `pytest` (or equivalent) run output |
| R4 | Resource awareness (8) | Caps bind (tested); fixed-length fallback chain (no loop); one classify call with capped tokens | Cap test; chain-length test |

## Part C: Stretch (cap +10)

| Stretch | Plan | Points |
|---------|------|--------|
| Load depth, N>=5 concurrent | `tests/test_concurrency.py` written (6 concurrent requests); not run yet | 2 (pending) |
| Chaos depth, faults at every pattern | Built: fault switch per pattern; offline test plus a deployed run breaking each of the 3 patterns (`tests/input-output-verification.txt`) | 3 |
| Step Functions (`Retry`/`Catch`) | Skipped (time) | 0 |
| CloudWatch dashboards/alarms | Skipped (time) | 0 |

## Oral Check Coverage (README section "Q&A")

- How task shape maps to a pattern; classify -> select -> execute -> evaluate -> fallback
- `classify_task` output and each executor's contract
- Force a pattern to fail -> fallback fires; rationale logged per choice
- Run 3 request types -> 3 patterns; demonstrate fallback
- Bedrock auth (IAM, no key); fresh deploy; status poll path
- Hardest/faked part (honest); when the wrong pattern would be chosen

## Demo Header

- [x] Fresh `cdk deploy` (2026-11-30, stack `suman-adaptive-router`, us-east-1; page via CloudFront + S3, API via API Gateway)
- [ ] Live demo or recording

## Evidence collected

| Evidence | Where |
|----------|-------|
| 3 request types -> 3 patterns + fallback, on the deployed API | `evidence/routing-log.md`, `evidence/routing-log.json` |
| Input and full output for 3 normal runs and each break (collaborative, hierarchical, swarm) | `tests/input-output-verification.txt` |
| Offline tests | `pytest -q`: 50 passed, 5 live skipped |
| Real classifier, 3 types -> 3 patterns | `RUN_LIVE=1 pytest -m live tests/test_routing_live.py`: 4 passed |
| Audit lines per routing step | CloudWatch group `/aws/lambda/suman-adaptive-router-worker` (`classified`, `pattern_step`, `request_finished`) |
