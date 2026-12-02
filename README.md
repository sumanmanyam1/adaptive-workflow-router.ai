# Adaptive Workflow Router

One entry point that picks an agent pattern at runtime (**swarm**, **hierarchical** or **collaborative**), logs why it chose it, and falls back gracefully when the chosen pattern underperforms.

Design decisions: [`docs/decisions/adr/ADR-001-router-design.md`](docs/decisions/adr/ADR-001-router-design.md) · Score sheet mapping: [`docs/decisions/06-scoresheet-traceability.md`](docs/decisions/06-scoresheet-traceability.md)

## Architecture

```text
+--------------+
|   Browser    |   loads the page, then polls GET /status/{id} every 2 s
+------+-------+
       | HTTPS
       v
+--------------------------------------------------------------------+
|  CloudFront   /                  -> private S3 bucket (index.html) |
|               /submit, /status/* -> API Gateway                    |
+--------------------------------------------------------------------+
       | /submit, /status/*
       v
+--------------------------------------------------------------------+
|           API Gateway (HTTP API, throttle 5 req/s, burst 10)       |
+---------------------------------+--------------------------+-------+
                                  | POST /submit             | GET /status/{id}
                                  v                          v
                     +-------------------------+   +-------------------+
                     |      Submit Lambda      |   |   Status Lambda   |
                     |  validate input, save   |   |  read the record  |
                     |  "pending" record       |   +---------+---------+
                     +----+---------------+----+             |
                          |               | put pending      | read
             async invoke |               v                  v
                          |    +---------------------------------------+
                          |    |  Amazon DynamoDB                      |
                          |    |  routing log + results                |
                          |    |  PK request_id, TTL 7 days            |
                          |    +---------------------------------------+
                          |                        ^
                          v                        | put final record
+--------------------------------------------------+----------------+
|  Worker Lambda (async, 15 min timeout)                            |
|                                                                   |
|  1. classify_task   one capped Bedrock call                       |
|                     -> task_shape, pattern, rationale             |
|  2. select          parallel     -> swarm                         |
|                     decomposable -> hierarchical                  |
|                     high_stakes  -> collaborative                 |
|  3. execute         swarm         <= 4 subtasks in parallel       |
|                     hierarchical  <= 3 steps, manager -> workers  |
|                     collaborative <= 2 rounds, peers + reviewer   |
|  4. evaluate        empty / too short / error / collab cap hit    |
|                     -> underperformed                             |
|  5. fall back       retry x2 -> escalate -> next pattern          |
|                     collaborative -> hierarchical -> swarm        |
|                     -> direct   (fixed chain, no loop)            |
|  6. final record    done / failed (no unlogged crash)             |
+---------+---------------------------------------------+-----------+
          | converse()                                  | audit JSON lines
          v                                             v
+------------------------------+          +------------------------------+
|  Amazon Bedrock              |          |  CloudWatch Logs             |
|  claude-sonnet-4-6           |          |  one line per routing step   |
|  IAM role, no API key        |          |  retention 7 days            |
+------------------------------+          +------------------------------+
```

![Architecture diagram](docs/architecture.png)

All of it is one CDK stack (`infra/router_stack.py`) in `us-east-1`. The page is served from a private S3 bucket through CloudFront, which also forwards `/submit` and `/status/*` to the API Gateway HTTP API, so the page and the API share one address. All resources are named with the prefix `suman-adaptive-router`.

## Routing logic

`classify -> select -> execute -> evaluate -> fallback` (`src/router/engine.py`)

1. **Validate** (`router/schemas.py`): the request must be a non-empty string of at most 2000 characters. Bad input is rejected with a 400 before any model call.
2. **Classify** (`router/classify.py`): one Bedrock call with at most 300 output tokens returns `{task_shape, pattern, rationale, confidence}`. If the reply is invalid, has no rationale, or the call fails, a keyword rule picks the pattern and writes its own rationale (`source: "rule"`). Every choice has a rationale.
3. **Select**: `parallel -> swarm`, `decomposable -> hierarchical`, `high_stakes -> collaborative`.
4. **Execute** the chosen pattern within its cap.
5. **Evaluate** (`router/evaluate.py`): an empty result, a result under 20 characters, or an error counts as underperforming. Collaborative also counts as underperforming when the reviewer has not approved within its 2 rounds. Swarm and hierarchical do not fail on their cap: they cut the work to 4 subtasks or 3 steps and still return the result (`capped: true`).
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
cdk deploy                                      # prints SiteUrl (the page) and ApiUrl
```

Chaos option, which forces patterns to underperform for every request: `cdk deploy -c fault_patterns=collaborative,hierarchical`.

**Scripts with safety checks** (they use an AWS profile you name; they never guess one):

```bash
.venv/bin/python scripts/deploy.py  --profile <profile> --dry-run   # checks, offline tests and `cdk diff`; deploys nothing
.venv/bin/python scripts/deploy.py  --profile <profile>             # same, then asks you to type the account id, then deploys
.venv/bin/python scripts/destroy.py --profile <profile> --dry-run   # lists what would be deleted
.venv/bin/python scripts/destroy.py --profile <profile>             # asks you to type the account id, then deletes the whole stack
```

`destroy.py` removes everything this project created (table and records, Lambdas, API, CloudFront, S3 bucket, roles, logs). It leaves the shared `CDKToolkit` bootstrap stack alone.

> Known issue: when these scripts were tried, the `cdk` step failed with *NoCredentials* for an SSO profile, even though the AWS CLI worked with the same profile. The checks, the dry run and the confirmation work; the `cdk deploy` / `cdk destroy` step itself has not yet succeeded through the scripts. If it fails, delete the stack directly with `aws cloudformation delete-stack --stack-name suman-adaptive-router --profile <profile> --region us-east-1` (it removes the same resources and empties the bucket first).

If `cdk synth` fails with *"Cannot use the jsii package cache"*, either `chmod g-w ~/.cache/aws` or run with `JSII_RUNTIME_PACKAGE_CACHE=disabled`.

## Demo

1. Open the `SiteUrl` in a browser.
2. Paste each request from `tests/demo_requests.py`. Each one should show a different pattern, with its rationale and pattern path.
3. Fallback: choose **break collaborative** in the fault switch and send the collaborative request. The page shows `collaborative` underperforming twice, then escalation, then success on `hierarchical`.
4. Evidence: `python scripts/run_demo.py --api <ApiUrl>` writes `evidence/routing-log.json` and `evidence/routing-log.md`. `tests/input-output-verification.txt` holds the input and full output of three normal runs and a run with each pattern broken.
5. Load (stretch): `API_URL=<ApiUrl> .venv/bin/python -m pytest -m live tests/test_concurrency.py -s` (6 concurrent requests).

## Q&A (oral check)

- **How does task shape map to a pattern?** Parallel parts go to swarm, dependent steps go to hierarchical, and costly decisions go to collaborative (see Routing logic).
- **When would the wrong pattern be chosen?** Mixed requests, for example "compare 3 vendors and decide which is safest", look both parallel and high-stakes. The rule fallback also matches keywords like "should" without understanding them.
- **What does `classify_task` return?** See `TOOL_SCHEMAS["classify_task"]["output"]`.
- **How do I force a fallback?** Use the fault switch in the UI (`force_fail`) or `FAULT_PATTERNS` at deploy time.
- **How does Bedrock auth work?** The Lambda IAM role has only `bedrock:InvokeModel` on the model and inference profile. There is no API key.
- **What is the status poll path?** `GET /status/{id}` every 2 seconds until `done` or `failed`.
- **What is the hardest or faked part?** The fault switch simulates underperformance with an empty result. "Underperforming" is a deterministic check, not a quality score, so a plausible but poor answer is not caught. *(Add your own notes here.)*
