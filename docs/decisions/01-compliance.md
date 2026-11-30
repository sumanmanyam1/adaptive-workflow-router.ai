# Compliance & Data Landscape

**Date**: 2026-11-30 | **Author**: suman manyam | **Status**: Draft
**Review status**: Not needed (non-regulated demo project)

## Applicable Frameworks

None. Demo project, no regulated data, no login.

## Data Classification

| Data Type | Sensitivity | Applicable Framework | Residency |
|-----------|-------------|---------------------|-----------|
| Demo request text (made-up/public) | Low | None | us-east-1 |
| Routing log (pattern, rationale, outcome) | Low | None | us-east-1 |
| Pattern results | Low | None | us-east-1 |

## Compliance Requirements (Granular)

### Selected Controls — Require Software Implementation

| CR ID | Framework | Control Ref | Title | What Must Be Built | Evidence Needed |
|-------|-----------|-------------|-------|-------------------|-----------------|
| CR-1 | Project safeguard | n/a | No-personal-data notice | Visible "demo only, do not enter personal data" notice on the page | Screenshot / `index.html` |
| CR-2 | Project safeguard | n/a | Record expiry | DynamoDB TTL on routing log and result records | CDK table config shows TTL attribute |

### Excluded Controls — With Reasoning

| Control Ref | Title | Exclusion Reason |
|-------------|-------|-----------------|
| GDPR / SOC2 / HIPAA / PCI | All formal frameworks | Demo data only, no real personal or regulated data |

## Data Residency

- **Region**: us-east-1
- **Constraint**: None required; follows the fixed deploy region
- **Cross-region allowed**: n/a (Bedrock `us.` inference profile may route within US regions)

## Third-Party Data Flows

| Partner/Vendor | Data Shared | Direction | Compliance Impact |
|---------------|-------------|-----------|-------------------|
| AWS Bedrock (Anthropic Claude) | Demo request text | Out | None (demo data) |

## Compliance Review Checkpoint

- **Review status**: Not needed (internal/non-regulated)
- **Reviewer**: n/a
- **Review date**: n/a
- **Notes**: Revisit if real user data is ever allowed.

## Traceability

CR-1 and CR-2 generate tasks in Build and are checked by `validate`.

## Open Questions

- TTL length for records (e.g., 7 days)?
