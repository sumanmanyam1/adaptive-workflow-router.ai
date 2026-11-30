# Decision Backlog

**Date**: 2026-11-30 | **Author**: suman manyam | **Status**: Draft

| ID | Decision | Status | Resolved in |
|----|----------|--------|-------------|
| D-1 | Async flow (Lambda + poll vs Step Functions) | Decided | ADR-001 #1 |
| D-2 | Classification method and output schema | Decided | ADR-001 #2 |
| D-3 | Executor design and caps per pattern | Decided | ADR-001 #3 |
| D-4 | Definition of "underperforming" | Decided | ADR-001 #4 |
| D-5 | Retry limit and escalation | Decided | ADR-001 #5 |
| D-6 | Fallback order | Decided | ADR-001 #6 |
| D-7 | Data model and TTL | Decided (TTL length open) | ADR-001 #8 |
| D-8 | Test strategy (live vs mocked) | Decided | ADR-001 #9 |
| D-9 | IAM scope for Bedrock | Decided | ADR-001 #10 |
| D-10 | Language/runtime for Lambdas and CDK | Decided: Python for CDK, Lambdas, tests | Build scaffold |
| D-11 | TTL length | Decided: 7 days (CDK `time_to_live_attribute="ttl"` + Lambda sets `ttl`); export evidence log to repo | Build scaffold |
| D-12 | Demo request texts | Decided: swarm = Python/Go/Rust summaries; hierarchical = 3-day Lambda workshop plan; collaborative = store payments vs Stripe; fallback via fault switch | Build, first task |

## Next Step

All decisions resolved. Build: scaffold.
