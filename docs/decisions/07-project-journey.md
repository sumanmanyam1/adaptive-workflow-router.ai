# Project Journey and Decision Record: Adaptive Workflow Router

**Author**: suman manyam | **Covers**: 2026-11-30 (Define, Decide, scaffold) to 2026-12-01 (review, fixes, deploy, evidence)
**Status**: Snapshot of the project after the first deploy and evidence run. Nothing from the review session has been pushed to GitHub yet.
**How to read it**: sections 1 to 3 explain what was asked and what was designed. Section 4 lists every question you asked, in order. Section 5 explains each working step in detail. Section 6 is the full decision table. Section 7 lists mistakes and corrections. Section 8 lists evidence and numbers. Section 9 lists what is left.

Terms are technical on purpose, because a grader will use them. A line starting with **In plain words** says the same thing in everyday language.

On purpose, this document contains no AWS account number, no SSO profile name and no live URLs. The deployed page and API are unauthenticated and call a paid model, so publishing their addresses would invite abuse. Get the addresses from the `cdk deploy` outputs (`SiteUrl`, `ApiUrl`).

---

## 1. What the project is and what it had to satisfy

### 1.1 The product
One entry point (a web form) that picks an agent pattern at runtime, logs why, and falls back when the pattern underperforms.

| Pattern | Used when | How it works | Cap |
|---|---|---|---|
| swarm | independent parts (parallel) | split into subtasks, workers run in parallel threads, one call combines them | 4 subtasks |
| hierarchical | dependent steps (decomposable) | a manager plans, workers run steps in order seeing earlier results, the manager merges | 3 steps |
| collaborative | costly decisions (high-stakes) | Peer A (best answer) and Peer B (risks) draft, a reviewer approves or asks for a revision | 2 rounds |
| direct | last fallback only | one model call | 1 call |

**In plain words**: you type any request. An AI first decides what kind of request it is, then hands it to the right team of AI workers. If the team gives a bad answer, the router tries a simpler team. Every decision and its reason is written down.

### 1.2 The two documents the work is judged against
- `mini-project-advanced-09-adaptive-workflow-router.md` (the spec): web form through API Gateway HTTP API to Lambda; results rendered on the page with an async short poll; tools `classify_task`, `run_swarm`, `run_hierarchical`, `run_collaborative`; four Day-4 reliability patterns (max iterations, error recovery, guardrails, audit log); services Lambda, Bedrock `converse()`, API Gateway HTTP API, IAM, CDK, DynamoDB; model `us.anthropic.claude-sonnet-4-6` in `us-east-1`; Step Functions is a stretch; unauthenticated demo.
- `mini-project-advanced-09-score-sheet.md`: pass is 75 or more out of 100 AND Gate 1 = Y AND Gate 2 = Y.
  - Gate 1: at least 3 of 4 Day-4 patterns present and working.
  - Gate 2: the invariant is proven by a run or test (3 request types give 3 patterns with logged rationale, and a graceful fallback is shown).
  - Part A, Core (55): router design 15, tools and contracts 10, Day-4 reliability 15, CDK deploy 10, README plus diagram 5.
  - Part B, Resilience (45): invariant under stress 15, failure handling 12, automated routing/fallback test 10, resource awareness 8.
  - Part C, Stretch (capped at +10): Step Functions 4, chaos depth 3, load depth 2, dashboards 1.
  - Oral check topics: how shape maps to pattern, `classify_task` output, forcing a fallback, Bedrock auth, status poll path, the wrong-pattern case, the hardest or faked part.

### 1.3 Fixed constraints (from the spec and your answers)
AWS `us-east-1`; CDK; Bedrock via IAM role with no API key; Lambda, API Gateway HTTP API, DynamoDB; solo project; 2 to 3 day build; cost target under about $10; unauthenticated demo; Python everywhere (CDK, Lambdas, tests; decision D-10).

### 1.4 How the work was organised (Compass)
Compass guides work in phases: Explore, Define, Decide, Build, Ship, Evolve. State is in `.compass/` (`state.json`, `context.json`, `config.yml`). The project is in **solo mode**, so role questions were skipped.

| Phase | Status | Notes |
|---|---|---|
| Explore | skipped | the spec and score sheet already decided the idea |
| Define | complete | brief, compliance, stakeholders, NFRs, risks, backlog, score-sheet traceability |
| Decide | complete, fast mode | one ADR (ADR-001) holding ten decisions |
| Build | in progress | scaffold generated, 47 tests passing at session start, deployed during this session |

### 1.5 Working rules you set during the session
These shaped how everything below was done.
1. **Do not change code without your approval.** Set in the message "do not change the code without my approval i had a doubts". From then on, every code change was described first and applied only after "go", "all", "add s3", "remove detail" or similar.
2. **Tell me the plan first, in simple language.** Asked repeatedly ("tell me what you are going to do").
3. **Technical terms are fine, with a short plain note** ("add tech terms if you use, add a short note in simple lang").
4. **Say it briefly** when asked ("in brief with simple lang").
5. **Deploys need an explicit confirmation of the AWS account** (the Compass deploy gate).

---

## 2. Decisions made before this session (Define and Decide phases)

These are recorded in `00` to `06` and ADR-001. They are summarised here with their reasons, because the later work follows from them.

### 2.1 Define phase

| Item | Decision | Why |
|---|---|---|
| Users | Anyone sending varied free-text requests through an unauthenticated web form | The spec says "unauthenticated demo" |
| Success metrics | 3 types to 3 patterns; rationale logged; fallback demonstrated; 4 reliability patterns; automated test; one-command deploy; score at least 75 with both gates | Taken straight from the score sheet |
| Out of scope | SES email, S3 file trigger, scheduled runs, authentication, Step Functions (stretch only) | Not needed for the invariant; time-boxed build |
| Compliance | No formal framework. Two project safeguards: **CR-1** a "demo only, no personal data" notice on the page; **CR-2** DynamoDB TTL so records expire | Demo data is low-sensitivity, but it is stored, so it should not live forever |
| Stakeholders | Solo: you drive and approve everything; others are "informed" only | One decision maker, so no escalation path is needed |
| Non-functional requirements | 22 of them (NFR-1 to NFR-22). Key ones: result within 60 s (NFR-2); stable under 5 or more concurrent requests (NFR-3); under about $10 (NFR-6); every pattern capped (NFR-7); fixed, non-looping fallback chain (NFR-10); one classify call per request (NFR-11); input validation before any model call (NFR-12); mandatory rationale in the audit log (NFR-13); no unlogged crash (NFR-14); IAM-only Bedrock access, no key (NFR-20) | Reliability items come straight from spec section 4 and are non-negotiable |
| Priority when goals conflict | 1) correct routing and fallback, 2) low cost, 3) speed | The invariant is what is graded |
| Risks | RK-1 classifier picks the wrong pattern; RK-2 "underperforming" never fires or fires too often; RK-3 Bedrock access or 60 s limit; RK-4 many model calls raise cost; RK-5 one-day build for a 2 to 3 day spec; RK-6 fresh deploy fails on demo day | Each has a mitigation. The riskiest bet was RK-1/RK-3, so the real classifier was to be tested first |
| Assumptions | AWS account with CDK bootstrapped and Bedrock access; demo data only; Lambda async invoke plus polling counts as the spec's "async short poll" | Written down so they could be checked later (they were, see 5.9) |

### 2.2 Decide phase: the ten decisions in ADR-001

| # | Decision | Why this choice | Alternative not chosen |
|---|---|---|---|
| 1 | **Async flow**: a Submit Lambda validates and saves a `pending` record, starts a Worker Lambda asynchronously, and returns a request id. The page polls `GET /status/{id}`. | API Gateway waits at most 30 s, and the router can take 40 s or more. Async plus polling is what the spec asks for and needs no extra service. | Step Functions (more CDK and time) |
| 2 | **Classification**: one Bedrock call returns JSON `{task_shape, pattern, rationale, confidence}`, with a token cap. If the reply is invalid, a keyword rule decides and writes its own rationale. | One capped call bounds cost (NFR-11). The keyword fallback guarantees a rationale always exists (NFR-13). | Several calls or a multi-step classifier |
| 3 | **Executors are small and capped**: swarm up to 4 subtasks in threads; hierarchical up to 3 steps; collaborative 2 peers plus a reviewer for up to 2 rounds. | Caps bound time and cost (R4). Small executors fit a one-day build. | Open-ended loops |
| 4 | **"Underperforming" is a deterministic check**: empty result, too short, or an error (collaborative also counts failing to be approved in 2 rounds). | Deterministic checks are testable offline and repeatable. | An LLM judge (cost, non-determinism, harder to test) |
| 5 | **Retry 2 times, then escalate** to the router. | Gives transient failures a second chance, then stops. | Unlimited retries |
| 6 | **Fixed fallback chain** collaborative, hierarchical, swarm, direct. It cannot loop. | Ordered from most to least complex, so each step is simpler than the last (R4: bounded). | A dynamic or cyclic fallback |
| 7 | **Top-level handler**: any crash becomes a logged `failed` record. | "No unlogged crash" (R2). | Letting the Lambda fail silently |
| 8 | **One DynamoDB table**, key `request_id`, holding status, input, classification, rationale, `pattern_path`, result, timestamps and a TTL. | One table is the simplest model for a routing log plus results. | Separate log and result tables |
| 9 | **Tests**: a live classifier test (3 types to 3 patterns), mocked forced-failure tests, cap and chain tests, a concurrency test, a per-pattern fault switch. | Maps onto Gate 2, R3 and the stretch items. | Live-only or mock-only testing |
| 10 | **Security**: the worker role gets only `bedrock:InvokeModel` on the one model and its inference profile, and only the table access each function needs. No API key. | Least privilege; the spec says "no API key". | Broad Bedrock permissions |

**In plain words**: the AI picks the method, small capped methods do the work, a fixed backup chain catches failures, and everything is written down.

### 2.3 Smaller decisions (backlog D-10 to D-12)
- **D-10**: Python for CDK, Lambdas and tests (one language, less setup).
- **D-11**: record expiry **7 days** (long enough to review a demo, short enough not to keep data).
- **D-12**: the three fixed demo requests and the fault switch. Swarm: a one-paragraph summary each of Python, Go and Rust. Hierarchical: plan a 3-day beginner AWS Lambda workshop. Collaborative: should a small startup store customer payment data itself or use Stripe. Fixed requests make the evidence repeatable.

### 2.4 Build scaffold (before the session)
A serverless-agent scaffold in Python CDK. At session start: 47 tests passed and 5 live tests were skipped, `cdk synth` worked, nothing was deployed (`state.json`).

---

## 3. The system as it exists now

### 3.1 Request flow
1. The browser opens the **CloudFront** address. CloudFront serves `index.html` from a **private S3 bucket**.
2. The page sends `POST /submit`. CloudFront forwards it to **API Gateway** (HTTP API, throttle 5 requests per second, burst 10).
3. **Submit Lambda** validates the input, saves a `pending` record in **DynamoDB**, starts the Worker with an asynchronous invoke, and returns 202 with a request id. If the Worker cannot be started it saves a `failed` record and returns 503.
4. **Worker Lambda** (900 s timeout, 512 MB, reserved concurrency 10): saves `running`; classifies the request (one Bedrock call, 300 tokens); selects the pattern; runs it; evaluates the result; retries twice, escalates and falls back along the fixed chain if needed; saves the final `done` or `failed` record. It also writes one JSON audit line per routing step to CloudWatch.
5. The page polls `GET /status/{id}` every 2 seconds. **Status Lambda** reads the record. The page shows the pattern, rationale, pattern path and result.

### 3.2 What is deployed (one CloudFormation stack, `suman-adaptive-router`, `us-east-1`)
- DynamoDB table `suman-adaptive-router-routing` (TTL on `ttl`).
- Lambdas `suman-adaptive-router-worker`, `-submit`, `-status`, each with a log group `/aws/lambda/<name>` (7-day retention) and its own IAM role.
- API Gateway HTTP API `suman-adaptive-router-api` with two routes: `POST /submit` and `GET /status/{id}`.
- Private S3 bucket `suman-adaptive-router-frontend-<account>` and a CloudFront distribution in front of it and the API.
- CDK helper resources: a page-upload Lambda with an AWS CLI layer, and an auto-delete Lambda that empties the bucket on `cdk destroy`.
- Tags `owner=suman` and `project=adaptive-workflow-router` on the main resources.
- In numbers: the template holds 34 resources (35 counting CDK metadata) and 4 outputs (`SiteUrl`, `ApiUrl`, `TableName`, `WorkerFunctionName`).

### 3.3 Code layout
```
app.py                       CDK entry; stack id suman-adaptive-router
infra/router_stack.py        the whole stack
src/submit, status, worker   the three Lambda handlers
src/router/                  engine.py (route), classify.py, fallback.py, evaluate.py, schemas.py, log.py
src/patterns/                swarm.py, hierarchical.py, collaborative.py, direct.py, base.py
src/common/                  config.py (every limit), bedrock.py, jsonutil.py, http.py
src/ui/index.html            the page (served from S3)
tests/                       offline tests, live tests, demo_requests.py, input-output-verification.txt
scripts/run_demo.py          drives the deployed API and writes evidence/
evidence/                    routing-log.json and routing-log.md
docs/                        decisions, architecture.png, the PowerPoint deck, this file
```

---

## 4. Every input you gave, in order, and what it led to

| # | You said (shortened) | What it led to |
|---|---|---|
| 0 | Session start with the README and the Compass instructions | Compass read its activation steps, ran the update check (nothing to update), read the git identity and the `.compass/` state, and greeted you in the Build phase |
| 1 | "begin" | Welcome back message, project state summary, proposal to run the AWS account check before deploying |
| 2 | "read code first ?" | I read the router, patterns, handlers and CDK stack and reported five issues (see 5.1) |
| 3 | "tell me the code structure" | Folder tree and request flow explanation |
| 4 | "tell me your understanding first... merge the patterns files into one so I can explain in story mode" | Plan only: one `patterns` file in four "chapters" |
| 5 | "show me how you are going to write, I will verify" | A full draft of the merged file shown in chat, not written |
| 6 | "explain the fault switch by code lines" | A line-by-line walkthrough of the switch (see 5.3) |
| 7 | "if I say restructure so a beginner can explain, what will you do?" | A proposal for a five-file "chapter" layout |
| 8 | "if I say go ahead, do you change the code in those files?" | Exactly what would change (imports, renamed constants, handler paths, tests) and what would not |
| 9 | "first write the html based on the score sheet... explain code in detail" | Plan for an explainer HTML |
| 10 | "add tech terms, with a short plain note" | Confirmed the style rule (1.5 rule 3) |
| 11 | "a detailed explanation for every Python file: functions, path, line numbers" | Two HTML pages were written: `code-walkthrough.html` and `code-reference.html` (later deleted by you) |
| 12 | "do not change the code without my approval, I have doubts" | Rule 1 in 1.5 |
| 13 | "what does `ThreadPoolExecutor` mean" | Explained threads and `parallel_map` (5.2) |
| 14 | "the import on line 5 of collaborative, where is it called" | Where `parallel_map`, `PatternError`, `CapExceeded` are defined and used |
| 15 | "what does that line mean" | Word-by-word explanation of the import |
| 16 | "what is remaining" | A to-do list: fixes, restructure, live test, deploy, evidence |
| 17 | "2" then "all" | The four fixes A to D were approved and applied (5.1) |
| 18 | "in simple language, in brief" | Shorter summaries of the fixes |
| 19 | "what is next" then "1" | The reference page was regenerated with the new line numbers |
| 20 | "skip (restructure) and go for the live test and the deploy" | Restructure dropped. Deploy gate started (5.4) |
| 21 | "make sure the CDK services are named with the prefix suman" | Naming plan shown, later applied (5.6) |
| 22 | "do we have Step Functions?" then "why skipped?", "how do I gain marks without it?", "how did you do it without it?" | The Step Functions discussion (5.7). No code change |
| 23 | "what if we add Step Functions, will local code change?" then "go with option 1, show me the lines" | Option 1 (a thin wrapper) was drafted, then you said "no need of Step Functions" |
| 24 | "how many agents are there? I think three" | Answer: 3 patterns plus a router agent, 10 or 11 role prompts (5.8) |
| 25 | "now read the folder, I removed some files" | I found the two HTML pages missing and everything else intact |
| 26 | "push to git and remove from git whatever is not in local" | I found nothing to remove from git (5.10) |
| 27 | "push to git first?" then "deploy first then git?" | Agreed order: deploy first, push later |
| 28 | "go" (twice) | Started the deploy gate checks |
| 29 | "I have an administrator account, what do I run?" | Terminal steps for credentials. You signed in through SSO |
| 30 | "I had already done everything, check once" | Read-only account checks (5.4) |
| 31 | "1", "2", "3" | Step 1: saved the account in `.compass/context.json`. Step 2: live classifier test. Step 3: `cdk diff` |
| 32 | "where do I host the frontend if there is no S3 or CloudFront?" then "I think I have to use S3 or CloudFront" | I checked the spec: not required. You chose to add it (5.5) |
| 33 | "first tell me the changes, big or small?" | Size estimate and draft code, then "add s3" |
| 34 | "does it have dead code?" then "check the handlers" | Dead-code scan (5.11) |
| 35 | "remove detail" | The unused `detail` field was removed |
| 36 | "cdk diff" | Second diff: 39 additions, no changes or deletions |
| 37 | "did every service use the suman prefix?" | Honest check of real names (5.6) |
| 38 | "deploy" | The deploy (5.9) |
| 39 | "evidence" | The evidence run (5.12) |
| 40 | "add a txt with input and output for every break, and without breaking" then "put it in the tests folder" | `tests/input-output-verification.txt` (5.12) |
| 41 | "I added the PPT in docs: go through it, make changes, check the score sheet and spec" | The deck was updated, the diagram was redrawn, the compliance check was done (5.13 and 5.14) |
| 42 | "had you updated the PPT?" and "the png?" | Verified both files on disk |
| 43 | "create a detail .md file of everything" | This document |

Several of your messages were sent while I was answering and cut a response short. In each case I answered the newer, fuller version of the question.

---

## 5. The work in detail, with reasons

### 5.1 Code review and the four fixes

**What I found** (reading `engine.py`, `fallback.py`, `classify.py`, the four patterns, the three handlers and the CDK stack):
1. The 600 s budget was only checked between patterns, not inside one, so a slow run could hit the 900 s Lambda limit and leave a request stuck on `running`.
2. The README said a cap hit counts as underperforming, but only collaborative did that. Swarm and hierarchical truncate to their cap and still succeed (`capped: true`).
3. If the worker could not be started, the `pending` record stayed forever and the caller got an unhandled error.
4. The unauthenticated endpoint had only API throttling (5 per second) to bound Bedrock cost; the worker had no concurrency limit.
5. The deploy used whatever AWS credentials were active, and the account map was empty.

**The four fixes, all approved with "all"**

| Fix | Change | Why this way | Honest limit |
|---|---|---|---|
| A. Time budget | The worker computes `min(600 s, time left - 120 s)` from the Lambda context and passes it down. `fallback.py` checks it **before every attempt**. A skipped pattern is logged as `skipped`, not `escalated`. | Cheap and testable offline with a fake clock | It only stops new attempts from starting late. An attempt already running can still reach the 900 s limit |
| B. README | Two sentences reworded to say only collaborative fails on its cap | The docs must match the code | None |
| C. Submit failure | The invoke is wrapped in `try/except`. On failure the record becomes `failed` and the caller gets 503. | No request should hang forever; the caller gets a clear message | None |
| D. Cost guard | `reserved_concurrent_executions=10` on the worker | Caps simultaneous Bedrock callers | Could fail on an account with a very low Lambda limit. Checked later: this account allows it (5.4) |

Three tests were added (budget before each attempt, the worker budget margin, the 503 path). Result: 47 passed became **50 passed, 5 live skipped**.

### 5.2 Questions about the code
- **`ThreadPoolExecutor`** (`patterns/base.py` line 25): runs several jobs at once in threads. It is used by swarm (workers) and collaborative (the two peers). The `safe` wrapper returns `(True, value)` or `(False, error)`, so one failing worker does not crash the rest. Hierarchical does not use it because each step needs the previous result.
- **The import on collaborative line 5**: it only brings three names from `patterns/base.py` into the file. They are used at `parallel_map` (peers), `PatternError` (both peers failed) and `CapExceeded` (no approval in 2 rounds). `fallback.py` catches `PatternError`, and `CapExceeded` is a subclass, so one `except` handles both.

### 5.3 The fault switch (how "break collaborative" works)
- Two sources are merged in `engine.py`: the per-request list from the page (`force_fail`) and the deploy-time setting `FAULT_PATTERNS`.
- `validate_request` accepts only names in `ALLOWED_FAULTS` (the four chain names), otherwise 400.
- In `fallback.py`, if the pattern is in the fault set, the real executor is **not called**. A fake result with an empty output is used, so `evaluate` marks it underperformed.
- Effect: collaborative underperforms twice, is escalated, and hierarchical runs for real.
- **It is simulated.** The classifier still chooses honestly, and a faulted pattern costs nothing because no model call is made. Real executor failures are covered only by the mocked tests.

### 5.4 The deploy gate and the AWS checks

| Step | What happened | Decision |
|---|---|---|
| Rules file | A command to read the Compass ship rules was denied by you, so I did not retry and followed the gate from my instructions | Respect the denial |
| First identity check | `InvalidClientTokenId`: the default credentials were stale | Stop. Never guess an account |
| SSO | You use IAM Identity Center. My tool only uses the default profile, so I needed the named profile | You supplied the profile name |
| Identity | Administrator role in a shared-looking account (72 Lambda functions already) | Show it and ask for confirmation |
| Read-only checks | CDK bootstrap present (version 34); no stack named `suman-adaptive-router`; Lambda concurrency limit 400 with 307 unreserved; Bedrock inference profile ACTIVE | Fix D is safe here |
| Account saved | The account was written to `cloud_account_map` in `.compass/context.json` after you chose step 1 | See 7 and 9: this is in a git-tracked file |
| Live classifier test | `RUN_LIVE=1 pytest -m live tests/test_routing_live.py`: **4 passed in 12 s**. The three demo requests gave swarm 0.97, hierarchical 0.92 and collaborative 0.95, all from the model, each with its own rationale | This is the real-model proof of Gate 2 and it also proved the role can invoke the model |

### 5.5 Frontend hosting: Lambda or S3 + CloudFront
- **Starting point**: a UI Lambda served `index.html` through API Gateway (same address, no CORS, no extra services).
- **Your question**: whether S3 or CloudFront is required.
- **What the spec says**: it ticks "Web form (API Gateway HTTP API to Lambda)" and "Rendered on the page". "File dropped in S3" is a trigger option that is not ticked. It does not require S3 or CloudFront for hosting, and the score sheet has no hosting line.
- **Your decision**: add S3 and CloudFront ("add s3").
- **Design**: one CloudFront address. The default route serves `index.html` from a private bucket through an origin access control. `/submit` and `/status/*` are forwarded to the API (no caching, all methods, HTTPS only). Because page and API share one address, `index.html` needed **no change** and no CORS is needed. The UI Lambda and its route were removed.
- **Side effects handled**: `src/ui/handler.py` and `src/ui/__init__.py` were deleted (dead code). The test that called the handler now reads `index.html` and checks the data notice and the relative URLs. README text and diagram were updated.
- **Trade-offs accepted**: CloudFront adds 5 to 10 minutes to a deploy and about 8 extra resources, including two CDK helper Lambdas whose names CDK chooses.

### 5.6 Naming with the `suman-` prefix
- **Plan**: one constant `PREFIX = "suman-adaptive-router"`. Explicit names for the table, the three functions, their log groups, the API and the bucket. The stack id is also `suman-adaptive-router`, so CloudFormation names the IAM roles and CDK helpers with that prefix. Tags `owner` and `project` on the main resources.
- **Why fixed names**: easy to find in the console. The cost is that only one copy of the stack can exist per account and region.
- **Checked against reality after the deploy**: table, three Lambdas, three log groups, API, bucket, all five IAM roles and both helper Lambdas start with `suman-adaptive-router-`. The Lambda layer (`SitePageAwsCliLayer...`) and the CloudFront distribution id do not. The distribution has the description `suman-adaptive-router frontend`. The OAC name uses the prefix without hyphens.

### 5.7 Step Functions: skipped, with reasons
- **State**: never in the code; a conscious decision in ADR-001 (Option 2 not chosen) and RK-5.
- **Why skipped**: time (one-day build for a 2 to 3 day spec); only +4 stretch points, and stretch only counts after the baseline passes; the same Retry and Catch behaviour already exists in `fallback.py` and is testable offline; a state machine would add a new deploy risk.
- **Option 1 considered** (a thin state machine around the worker with Retry and Catch): about 40 lines in the stack, a Submit change and docs. Its weakness is that the real logic would still be in Python, so a grader might not award the points. You answered "no need of Step Functions".
- **Marks without it**: the baseline (100) does not include it. You can still earn chaos depth (+3) and load depth (+2), up to about +6 with a dashboard.

### 5.8 How many agents
Three agent **patterns** (swarm, hierarchical, collaborative), one **router agent** (the classifier), and a direct fallback. An "agent" here is a role prompt to the same Claude model. There are 11 distinct prompts (counting the manager's plan and merge prompts separately), or 10 roles.

### 5.9 The deploy
- **First diff** (before S3): 28 resources, no changes or deletions (I reported 29 at the time; see section 7). This diff uploaded the template to the CDK assets bucket and created a temporary change set, which CDK removes itself. No stack was left behind (checked).
- **Second diff** (after the S3 change, naming and cleanup): **39 additions** (34 resources, 1 parameter, 4 outputs), no replacements.
- **Approval**: you replied "deploy" to a message that stated the account, region, profile and resource list.
- **Result**: the stack deployed in 277 seconds (317 s total), including CloudFront.
- **Smoke tests** through CloudFront (no model calls): page returned 200 and contained the data notice; an unknown id returned 404 from the API; an empty request returned 400; the raw API address returned 404 for `GET /` because the page no longer lives there.
- **CloudWatch check**: the worker log group holds the audit lines (`classified` with rationale, `pattern_step`, `request_finished`). My first query came back empty because of how I wrote the filter, not because the lines were missing.

### 5.10 Git questions
- **Request**: push, and remove from git whatever you deleted locally.
- **Finding**: `git ls-files --deleted` was empty, and the only tracked HTML file, `src/ui/index.html`, exists locally and on `origin/main`. The two explainer pages you deleted had never been committed, so there was nothing to remove.
- **State**: branch `main`, up to date with `origin/main` at the last fetch. **Nothing from this session has been committed or pushed.** `src/ui/handler.py` and `src/ui/__init__.py` are staged as deletions.
- **Agreed order**: deploy first, so that git holds the version that actually worked on AWS.

### 5.11 Dead-code review
- **Scan**: unused imports and unused module-level definitions across `src`, `infra` and `app.py`, plus a check of the three handlers.
- **Result**: no unused imports or functions. One genuinely dead item: the `detail` field every pattern returned but nothing stored or showed. It was removed from the three patterns, the `verdicts` list that only fed it, and the schema.
- **Kept on purpose**: the `subtasks` argument of `run_swarm` (it is in the spec's input list and in `TOOL_SCHEMAS`), the `now` and `table_name` parameters (test hooks), `TOOL_SCHEMAS` and `ROUTING_RECORD_FIELDS` (the written contracts the score sheet asks for), and the defensive branches in `evaluate.py` and the worker.

### 5.12 Evidence run on the deployed system
`scripts/run_demo.py` against the live API, then two extra break cases:

| Case | Chosen | Final | Time | Model calls |
|---|---|---|---|---|
| swarm request | swarm | swarm | 7.3 s | 5 |
| hierarchical request | hierarchical | hierarchical | 28.9 s | 5 |
| collaborative request | collaborative | collaborative | 33.2 s | 6 |
| break collaborative | collaborative | **hierarchical** (after 2 underperformed and 1 escalated) | 40.8 s | 5 |
| break hierarchical | hierarchical | **swarm** | 20.7 s | 6 |
| break swarm | swarm | **direct** | 4.8 s | 1 |

- All were `done`, all were classified by the model (not the keyword rules), and each has its own rationale. The script printed "INVARIANT MET".
- Files: `evidence/routing-log.json` and `.md`, and `tests/input-output-verification.txt` (six cases with input, break setting, classification, rationale, pattern path, chosen and final pattern, and full output).
- The text file was first written to `evidence/` and moved to `tests/` at your request.
- The outputs are real model answers and their wording changes between runs. Compare the routing path, not the text.

### 5.13 The PowerPoint deck and the architecture image
- **Deck**: 36 slides at the start, 37 now. It still described the UI Lambda, four Lambdas, the removed `detail` field, an empty `evidence/` folder, and old line numbers.
- **Changes**: rewrote the stale text on slides 3, 7, 11 to 14, 17 and 36 (old numbering); rebuilt the code slides for swarm, collaborative, schemas and the CDK stack **from the real source files**; added a new slide "8c. CDK: the page on S3 + CloudFront"; marked the load test as not run yet.
- **Check**: all 369 code rows on all slides match the source at their stated line numbers.
- **Limit**: LibreOffice could not open any file here, so the slides were never rendered. Please flip through the deck once in PowerPoint. The original deck is backed up outside the repo.
- **Image**: `docs/architecture.png` still showed the UI Lambda. It was redrawn at the same size and style with CloudFront, the private S3 bucket and the API, and checked by viewing it.

### 5.14 Compliance check against the spec and score sheet

| Area | Status | Notes |
|---|---|---|
| Gate 1 | Met | caps, retry and fallback, input guardrail and audit log all tested; audit lines confirmed in CloudWatch |
| Gate 2 | Met | live classifier test and the deployed run |
| Criteria 1 to 5 | Met | `cdk deploy` ran from scratch; no API key; README, diagram and demo steps present |
| R1 to R4 | Met | evidence files and tests |
| Stretch | Chaos +3 shown; load +2 not run yet; Step Functions and dashboards skipped | |
| Spec exit check | All met except "code pushed to GitHub" | |
| Spec submission | Repo not pushed; routing log present; **recording not done** | |

Two small differences from the spec wording, noted for the oral check:
- The spec lists `run_swarm` input as `subtasks: array`. Ours takes `task` and an optional `subtasks` (max 4) and splits internally.
- The spec says "messages array (short-term)" for memory. Every model call here is single-turn, with earlier results passed inside the prompt. DynamoDB holds the persistent record.

### 5.15 Teardown and the deploy/destroy scripts
- **Scripts**: `scripts/deploy.py` and `scripts/destroy.py` (shared helpers in `scripts/stackutil.py`, 15 tests in `tests/test_scripts.py`). Both require a named profile, show the account, and need the exact account id typed before acting; both have `--dry-run`. Deploy also checks the bootstrap stack, runs the offline tests and shows `cdk diff`.
- **What happened**: the destroy dry run listed 35 items correctly. The real `cdk destroy` then failed three times with *NoCredentials* (with `--profile`, with `AWS_PROFILE`, and with explicit temporary credentials), although the AWS CLI worked with the same SSO profile. The cause was not found.
- **How it was deleted**: after you reviewed the live resource list and approved, the stack was removed with `aws cloudformation delete-stack`. It reached `DELETE_COMPLETE` in about 100 s (2026-12-01 12:10 UTC). Table, bucket, Lambdas, CloudFront distribution and API were each checked and are gone.
- **Left behind**: two small log groups that Lambda created for the CDK helper functions (2.4 KB and 1.3 KB, no expiry). They were not part of the stack.

---

## 6. Decision table

| ID | Decision | Reason | Where it lives | Made |
|---|---|---|---|---|
| D-1 to D-9 | Async flow, classification, executors, evaluation, retry, fallback chain, data model, tests, IAM scope | See 2.2 | ADR-001 | Decide phase |
| D-10 | Python everywhere | One language, fast build | repo | Before session |
| D-11 | Records expire after 7 days | CR-2 | `config.TTL_DAYS`, table TTL | Before session |
| D-12 | Three fixed demo requests plus fault switch | Repeatable evidence | `tests/demo_requests.py` | Before session |
| S-1 | Do not restructure the code into chapter files | You skipped it to reach the deploy | none | This session |
| S-2 | Time budget checked before every attempt, with a 120 s margin | Reduce the stuck-on-`running` risk | `fallback.py`, `worker/handler.py`, `config.py` | This session |
| S-3 | README states that only collaborative fails on its cap | Docs match code | `README.md` | This session |
| S-4 | Submit returns 503 and marks the record `failed` if the worker cannot start | No hanging requests | `submit/handler.py` | This session |
| S-5 | Worker reserved concurrency 10 | Cost guard on an unauthenticated endpoint | `router_stack.py` | This session |
| S-6 | Prefix `suman-adaptive-router` on names, plus tags | Easy to find in the console | `router_stack.py`, `app.py` | This session |
| S-7 | Step Functions stays skipped | Time, small payoff, duplicate logic | ADR-001, traceability | Confirmed this session |
| S-8 | Frontend on private S3 behind CloudFront, API behind the same address | You chose it; no CORS and no page change needed | `router_stack.py` | This session |
| S-9 | UI Lambda and its handler removed | They became dead code | `src/ui/` | This session |
| S-10 | `detail` field removed | Dead data, never stored or shown | `src/patterns/*`, `schemas.py` | This session |
| S-11 | Deploy first, push to git afterwards | Git then holds the version that worked | process | This session |
| S-12 | Evidence includes all three break cases | Shows fallback at every pattern | `tests/input-output-verification.txt` | This session |

### 6.1 ADR-001 text that is now out of date
ADR-001 was written before these changes and has not been edited. If you want the record to match the build, write an **ADR-002** covering: the frontend on S3 and CloudFront (S-8), the naming scheme (S-6), the per-attempt time budget (S-2), reserved concurrency (S-5) and the 503 path (S-4). One line in ADR-001 #4 also lists "timeout" as a deterministic failure; the code treats a budget overrun as a skip, not an attempt failure.

---

## 7. Mistakes and corrections during the session

Recorded because the oral check asks for the "hardest or faked part", and honesty matters more than a clean story.

1. **`cdk diff` was not read-only.** I said it creates nothing. It uploaded the template to the CDK assets bucket and made a temporary change set. I checked afterwards: no stack was left behind.
2. **Tags and names of CDK helpers.** I first said the helper Lambdas would not carry the `suman-` name and that every resource would be tagged. The real result: helpers and roles do have the prefix; the layer and the distribution id do not; 16 of 35 resources carry the tags (the helper Lambdas and roles do not).
3. **Resource counts.** I told you the first diff showed 29 resources; recounting, it was 28. After the deploy I said 35 resources were created; the diff listed 34 resources plus 1 parameter plus 4 outputs (39 lines). The template counts 35 only because it includes CDK metadata.
4. **First CloudWatch check was empty.** My filter was wrong, not the logs. Re-checked by reading raw events.
5. **A first template inspection used the stale `cdk.out` file** from before the stack rename. Re-read the correct one.
6. **Documents out of date after changes**: the walkthrough and reference HTML pages, the deck and the diagram all needed regenerating after each code change. The two HTML pages were then deleted by you.
7. **A tool call was denied** (reading the Compass ship rules). I did not work around it.
8. **First Bedrock check was inconclusive** (the inference profile only showed as ACTIVE). The live test later proved the role can invoke the model.

---

## 8. Test and evidence inventory

| Item | Result |
|---|---|
| Offline tests (`pytest -q`) | 50 passed, 5 skipped |
| Skipped tests | 4 live classifier tests (need `RUN_LIVE=1`; run once during the session, 4 passed) and 1 load test (needs a deployed API; not run) |
| `cdk synth` | succeeds (needs `JSII_RUNTIME_PACKAGE_CACHE=disabled` on this machine because of a permission on `~/.cache/aws`) |
| Deploy | succeeded, 277 s |
| Deployed routing run | 4 cases at first, 6 with all breaks; all `done` |
| Audit log | verified in CloudWatch |
| Deck code rows vs source | 369 of 369 match |
| Not verified | the page in a real browser, the deck rendering, the load test |

---

## 9. Open items and known limits

**To do**
1. Open the page in a browser and try the three requests and "break collaborative". This is also your recording.
2. Make the recording of the three request types.
3. Decide about the AWS account number in `.compass/context.json` (tracked in git) and in the header of `tests/input-output-verification.txt`, then commit and push. Nothing from the session is committed.
4. Optional: run the load test (`tests/test_concurrency.py` with `API_URL` set), write ADR-002, tick the demo boxes in the traceability doc.
5. Done: the stack was deleted on 2026-12-01 (see 5.15). To run it again, deploy with `cdk deploy` or `scripts/deploy.py`.

**Known limits** (say these in the oral check)
- `evaluate()` is a length and emptiness check, not a quality score. A plausible but poor answer passes.
- The fault switch simulates failure with an empty result.
- The per-attempt time budget reduces but does not remove the chance of a stuck `running` record.
- A mixed request ("compare three vendors and decide which is safest") can be routed to the wrong pattern. The keyword fallback matches words like "should" without understanding them.
- The endpoint is unauthenticated. Throttling (5 per second) and the worker limit (10 at once) bound the cost, but there is no budget alarm.
- Only one copy of the stack can exist per account and region because of the fixed names.

---

## 10. Quick reference

```bash
# offline tests
.venv/bin/python -m pytest -q
# real classifier (needs AWS credentials with Bedrock access)
RUN_LIVE=1 AWS_PROFILE=<profile> .venv/bin/python -m pytest -m live tests/test_routing_live.py -s
# synth / diff / deploy (profile of the confirmed account)
JSII_RUNTIME_PACKAGE_CACHE=disabled cdk synth
cdk diff   --profile <profile>
cdk deploy --profile <profile>
# evidence from the deployed API
python scripts/run_demo.py --api <ApiUrl>
# stop all cost
cdk destroy --profile <profile>
```

Related documents: `00-project-brief.md` to `06-scoresheet-traceability.md`, `adr/ADR-001-router-design.md`, `README.md`, `docs/architecture.png`, `docs/adaptive-workflow-router-scoresheet.pptx`, `tests/input-output-verification.txt`, `evidence/routing-log.md`.
