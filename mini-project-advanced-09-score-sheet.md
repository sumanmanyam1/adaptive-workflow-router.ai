# Score Sheet — ADV09: Adaptive Workflow Router

**Pass:** ≥75/100 baseline **AND** Gate 1 = Y **AND** Gate 2 = Y. · Shape: runtime pattern router + executors (async short poll) · Model `us.anthropic.claude-sonnet-4-6` / `us-east-1` · **Invariant: 3 request types → 3 patterns with logged rationale; graceful fallback when a pattern fails**

`Student: ______________  Repo: ______________  Grader: ______  Date: ______  Demo: [ ]live [ ]rec  [ ]fresh cdk deploy`

### Gates — do first (any N ⇒ cannot pass, bonus forfeited)
| Gate | Pass? |
|------|-------|
| **G1 Reliability:** ≥3 of 4 Day-4 patterns present AND working | Y / N |
| **G2 Invariant proven:** routing log shows 3 request types → 3 patterns AND a graceful fallback is demonstrated — by a run/test | Y / N |

### Part A — Core (55)
| # | Criterion | Check (full = all ticked) | Score |
|---|-----------|---------------------------|-------|
| 1 | **Router design** | classifies task shape · selects swarm / hierarchical / collaborative at runtime · executors run chosen pattern · classify→select→execute→evaluate→fallback | __/15 |
| 2 | **Tools & data contracts** | `classify_task` `run_swarm` `run_hierarchical` `run_collaborative` · precise schemas · structured routing record | __/10 |
| 3 | **Day-4 reliability** *(Gate 1)* | per-pattern cap → escalate on repeated fail · fail → fall back to simpler pattern · chosen pattern + rationale logged · audit log per request | __/15 |
| 4 | **CDK deploy** | `cdk deploy` whole stack · Bedrock via IAM · **no API key** | __/10 |
| 5 | **README + diagram** | architecture + routing logic + **pattern catalog** · deploy + demo steps | __/5 |

### Part B — Resilience (45) — the meta-reasoning score
| # | Criterion | Check (evidence required, not claims) | Score |
|---|-----------|---------------------------------------|-------|
| R1 | **Invariant under stress** *(Gate 2)* | same entry point routes **three request types to three patterns**, each with a **logged rationale**, and **falls back gracefully** when the chosen pattern underperforms — shown | __/15 |
| R2 | **Failure handling** | underperforming pattern (no usable result within cap) → fallback, not outright failure · repeated failure escalates · no unlogged crash | __/12 |
| R3 | **Automated routing/fallback test** *(Gate 2)* | harness drives 3 request types asserting 3 patterns + forces a pattern to underperform asserting fallback · runnable | __/10 |
| R4 | **Resource awareness** | per-pattern iteration cap binds · fallback bounded (no loop) · classification cost bounded | __/8 |

`Patterns working (crit 3): __/4     CORE: ___/55   RESILIENCE: ___/45   BASELINE: ___/100  (pass ≥75 AND G1=Y AND G2=Y)`

Bands: full / ~70% core, ~60% resilience / ≤40%. Crit 3: all 4 demoed=15 · 3 of 4=~10 · ≤2=Gate 1 fails.

### Part C — Stretch (cap +10, baseline must pass first)
| Stretch | For ADV09 | Earned |
|---------|-----------|--------|
| Step Functions orchestration of the chosen pattern (`Retry`/`Catch`) | **natural** | __/4 |
| Chaos depth — fallback holds under faults injected at every pattern | **natural** | __/3 |
| Load depth — routing stable under N≥5 concurrent requests | applicable | __/2 |
| CloudWatch dashboards / alarms on routing metrics | optional | __/1 |

`STRETCH (capped +10): __/10        FINAL: ___/110     Pass: Y / N`

### Notes / follow-ups
`____________________________________________________________________`
`____________________________________________________________________`

### Oral check (tick covered)
Design: [ ] how task shape maps to a pattern [ ] classify→select→execute→evaluate→fallback ·
Tools: [ ] `classify_task` output [ ] each executor's contract ·
Reliability: [ ] force a pattern to fail → fallback fires [ ] rationale logged per choice ·
Invariant: [ ] run 3 different request types → 3 different patterns [ ] demonstrate a graceful fallback ·
AWS: [ ] Bedrock auth/no key [ ] fresh deploy [ ] status poll path ·
Understanding: [ ] hardest/faked part [ ] when would the wrong pattern be chosen

*Infinitra Studio · Week 7 · ADV09*
