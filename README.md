# Adaptive Workflow Router

One entry point that picks an agent pattern at runtime (**swarm**, **hierarchical** or **collaborative**), logs why it chose it, and falls back gracefully when the chosen pattern underperforms.

Design decisions: [`docs/decisions/adr/ADR-001-router-design.md`](docs/decisions/adr/ADR-001-router-design.md) · Score sheet mapping: [`docs/decisions/06-scoresheet-traceability.md`](docs/decisions/06-scoresheet-traceability.md)

## Architecture

```mermaid
flowchart LR
    U[Browser: index.html] -- GET / --> UI[UiFn]
    U -- POST /submit --> S[SubmitFn<br/>validate input]
    S -- pending record --> D[(DynamoDB<br/>routing log + results<br/>TTL 7 days)]
    S -- async invoke --> W[WorkerFn]
    U -- GET /status/id poll --> ST[StatusFn] --> D
    W -- classify + execute --> B[Bedrock converse<br/>claude-sonnet-4-6<br/>IAM role, no API key]
    W -- final record --> D
    W -- audit lines --> CW[CloudWatch Logs]
```

All of it is one CDK stack (`infra/router_stack.py`) behind an API Gateway HTTP API in `us-east-1`.

## Routing logic

`classify -> select -> execute -> evaluate -> fallback` (`src/router/engine.py`)

1. **Validate** (`router/schemas.py`): the request must be a non-empty string of at most 2000 characters. Bad input is rejected with a 400 before any model call.
2. **Classify** (`router/classify.py`): one Bedrock call with at most 300 output tokens returns `{task_shape, pattern, rationale, confidence}`. If the reply is invalid, has no rationale, or the call fails, a keyword rule picks the pattern and writes its own rationale (`source: "rule"`). Every choice has a rationale.
3. **Select**: `parallel -> swarm`, `decomposable -> hierarchical`, `high_stakes -> collaborative`.
4. **Execute** the chosen pattern within its cap.
5. **Evaluate** (`router/evaluate.py`): an empty result, a result under 20 characters, an error, or a cap hit counts as underperforming.
6. **Retry, escalate, fall back** (`router/fallback.py`): each pattern gets 2 attempts. After that it escalates to the router, which moves down a fixed chain: `collaborative -> hierarchical -> swarm -> direct`. The chain can't loop. If every step fails, the record ends as `failed` with a reason. The worker's top-level handler turns any crash into a logged `failed` record.

## Pattern catalog

| Pattern | When (task shape) | How | Cap |
|---------|-------------------|-----|-----|
| `run_swarm` | parallel: independent parts | split into subtasks, run workers in parallel threads, aggregate | 4 subtasks |
| `run_hierarchical` | decomposable: dependent steps | manager plans steps, workers run them in order with earlier results, manager merges | 3 steps |
| `run_collaborative` | high_stakes: costly mistakes | Peer A (best answer) and Peer B (risks) draft, reviewer approves or asks for a revision | 2 rounds |
| `run_direct` | last fallback only | single model call | 1 call |

Tool input/output schemas: `TOOL_SCHEMAS` in `src/router/schemas.py`. Routing record fields: `ROUTING_RECORD_FIELDS` in the same file.

## Reliability (Day-4 patterns)

| Pattern | Where |
|---------|-------|
| Max iterations | caps in `src/common/config.py`, enforced in `src/patterns/*`; tested in `tests/test_caps.py` |
| Error recovery | retry, escalate and fall back in `src/router/fallback.py`; tested in `tests/test_fallback.py` |
| Guardrails | input validation (`schemas.validate_request`), mandatory rationale, API throttling (5 req/s, burst 10) |
| Audit log | one JSON line per step in CloudWatch (`router/log.audit`) and a full routing record per request in DynamoDB |

## Run tests locally

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q                       # offline: Bedrock is mocked
RUN_LIVE=1 .venv/bin/python -m pytest -m live tests/test_routing_live.py -s   # real classifier, 3 types -> 3 patterns
```

## Deploy

Prerequisites: AWS credentials for the target account, access to `us.anthropic.claude-sonnet-4-6` enabled in Bedrock (us-east-1), and Node.js with the CDK CLI.

```bash
.venv/bin/pip install -r requirements.txt
cdk bootstrap aws://<ACCOUNT_ID>/us-east-1     # once per account/region
cdk deploy                                      # prints ApiUrl
```

Chaos option, which forces patterns to underperform for every request: `cdk deploy -c fault_patterns=collaborative,hierarchical`.

If `cdk synth` fails with *"Cannot use the jsii package cache"*, either `chmod g-w ~/.cache/aws` or run with `JSII_RUNTIME_PACKAGE_CACHE=disabled`.

## Demo

1. Open the `ApiUrl` in a browser.
2. Paste each request from `tests/demo_requests.py`. Each one should show a different pattern, with its rationale and pattern path.
3. Fallback: choose **break collaborative** in the fault switch and send the collaborative request. The page shows `collaborative` underperforming twice, then escalation, then success on `hierarchical`.
4. Evidence: `python scripts/run_demo.py --api <ApiUrl>` writes `evidence/routing-log.json` and `evidence/routing-log.md`.
5. Load (stretch): `API_URL=<ApiUrl> .venv/bin/python -m pytest -m live tests/test_concurrency.py -s` (6 concurrent requests).

## Q&A (oral check)

- **How does task shape map to a pattern?** Parallel parts go to swarm, dependent steps go to hierarchical, and costly decisions go to collaborative (see Routing logic).
- **When would the wrong pattern be chosen?** Mixed requests, for example "compare 3 vendors and decide which is safest", look both parallel and high-stakes. The rule fallback also matches keywords like "should" without understanding them.
- **What does `classify_task` return?** See `TOOL_SCHEMAS["classify_task"]["output"]`.
- **How do I force a fallback?** Use the fault switch in the UI (`force_fail`) or `FAULT_PATTERNS` at deploy time.
- **How does Bedrock auth work?** The Lambda IAM role has only `bedrock:InvokeModel` on the model and inference profile. There is no API key.
- **What is the status poll path?** `GET /status/{id}` every 2 seconds until `done` or `failed`.
- **What is the hardest or faked part?** The fault switch simulates underperformance with an empty result. "Underperforming" is a deterministic check, not a quality score, so a plausible but poor answer is not caught. *(Add your own notes here.)*
