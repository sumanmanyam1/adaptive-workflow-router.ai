# Risks & Assumptions

**Date**: 2026-11-30 | **Author**: suman manyam | **Status**: Draft

## Risks

| ID | Risk | Impact | Likelihood | Mitigation | Score sheet at stake |
|----|------|--------|------------|------------|----------------------|
| RK-1 | Classifier picks the wrong or inconsistent pattern for the 3 demo request types | High | Medium | Clear task-shape definitions + few-shot examples in prompt; temperature 0; JSON schema; test with 3 fixed demo requests early | G2, R1, R3 |
| RK-2 | "Underperforming" detection never fires, or fires too often | High | Medium | Deterministic checks (empty, parse error, cap hit, timeout); fault-injection switch to force it | G2, R2 |
| RK-3 | Bedrock model access not enabled, throttling, or multi-call patterns exceed 60 s | High | Medium | Check model access first; small caps; Lambda timeout set above worker budget; retry with backoff | Crit 4, NFR-2 |
| RK-4 | Swarm/collaborative make many model calls, raising cost | Low | Medium | Caps on subtasks/rounds; max tokens per call; mocked tests | R4, NFR-6 |
| RK-5 | One-day build for a 2-3 day spec | High | High | Skip Step Functions/dashboards; build gate items first; keep executors small | All |
| RK-6 | Fresh `cdk deploy` fails during demo (bootstrap, region, permissions) | High | Low | Run a fresh deploy once before demo; document bootstrap step in README | Crit 4, demo header |

## Assumptions

- AWS account available with CDK bootstrapped in us-east-1 and Bedrock access to `us.anthropic.claude-sonnet-4-6`.
- Demo data only (CR-1).
- Lambda async invoke plus polling is acceptable as the "async short poll" in the spec.

## Riskiest Bet

**RK-1 / RK-3**: real classifier routing the 3 demo requests to 3 different patterns, within Bedrock limits. Test this first in Build (one live classify call per demo request) before building executors.

## Open Questions

- None blocking.
