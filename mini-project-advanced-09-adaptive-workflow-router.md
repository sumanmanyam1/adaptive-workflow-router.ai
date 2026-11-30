# Mini-Project Spec: Adaptive Workflow Router

> **Week 7** · **Owner:** [student name]
> **Build budget:** 2–3 days · **Difficulty:** High
> **Deliverable:** A deployed orchestrator that chooses the agent pattern at runtime based on the request — swarm for parallelizable work, hierarchical for decomposable tasks, collaborative for high-stakes reasoning — and logs why it chose each.

---

## 1. Goal & User Outcome

**Who uses it:** Someone sending varied requests who wants each handled by the best-suited pattern automatically.

**What they get:** The same entry point routes different request types to different agent patterns, with a logged rationale and a graceful fallback if the chosen pattern underperforms.

**How they trigger it:**
- [x] Web form (API Gateway HTTP API → Lambda)
- [ ] File dropped in S3
- [ ] Scheduled run

**How they receive results:**
- [x] Rendered on the page (async — short poll)
- [ ] Outbound email via SES

---

## 2. Agent Design (Day 1)

| Part | This project |
|------|--------------|
| **Brain** (LLM + system prompt) | A router classifies the task and selects a pattern; executors run the chosen pattern |
| **Tools** (Hands) | `classify_task`, `run_swarm`, `run_hierarchical`, `run_collaborative` |
| **Memory** (Notebook) | messages array (short-term) + DynamoDB routing log + results |
| **Skills** (Playbook) | Classify → select pattern → execute → evaluate → fallback if weak |

**Pattern(s) applied:** All Day 1 patterns, **selected dynamically**; Day 3 workflow analysis to classify the task.

---

## 3. Tools (Days 2–3)

| Tool name | What it does | Real API or mock? | Input schema (fields) |
|-----------|--------------|-------------------|-----------------------|
| `classify_task` | Decide task shape (parallel / decomposable / high-stakes) | Bedrock | `request: string` |
| `run_swarm` | Fan out to parallel workers, aggregate | Internal | `subtasks: array` |
| `run_hierarchical` | Manager → workers decomposition | Internal | `task: string` |
| `run_collaborative` | Debate/review between peers | Internal | `task: string` |

---

## 4. Reliability & Guardrails (Day 4) — **Baseline, not optional**

- [x] **Max iterations** — each pattern capped; router escalates on repeated failure.
- [x] **Error recovery** — if a pattern fails, fall back to a simpler one.
- [x] **Guardrails** — input validated; the chosen pattern and rationale must be logged.
- [x] **Audit log** — classification, chosen pattern, rationale, and outcome per request.

**Project-specific guardrail rule (meta-reasoning invariant):** The router must **log a rationale** for every pattern choice, and if the chosen pattern underperforms (e.g., no usable result within the cap), it must **fall back gracefully** to another pattern rather than failing outright.

---

## 5. AWS Architecture (Day 6) — **Baseline**

| Service | Used for | Baseline / Stretch |
|---------|----------|--------------------|
| **Lambda** | router + pattern executors | Baseline |
| **Bedrock** (`converse()`) | Claude via IAM role | Baseline |
| **API Gateway (HTTP API)** | front door + status poll | Baseline |
| **IAM** | Bedrock permissions | Baseline |
| **CDK** | one-command deploy | Baseline |
| **DynamoDB** | routing log + results | Baseline |
| **Step Functions** | orchestrate the chosen pattern | Stretch |
| **SES** | — | Not used |

**Model ID:** `us.anthropic.claude-sonnet-4-6` · **Region:** `us-east-1`.

---

## 6. Thin UI

**Form fields the user fills:** a free-text request; results area shows the chosen pattern + rationale + output.

- [x] **Async:** page polls and renders the result plus the routing decision.

> Unauthenticated demo.

---

## 7. Exit Check (high bar)

- [ ] The **same entry point** routes **three different request types** to **three different patterns**
- [ ] A **rationale is logged** for each pattern choice
- [ ] A **graceful fallback** triggers when the chosen pattern underperforms (demonstrated)
- [ ] All four Day-4 reliability patterns demonstrated
- [ ] `cdk deploy` stands up the whole stack
- [ ] README: routing logic, pattern catalog, deploy + demo steps
- [ ] Code pushed to GitHub

---

## 8. Submission

- [ ] GitHub repo (CDK + Lambda + `index.html`)
- [ ] README as above
- [ ] Routing log showing three requests → three patterns + a fallback case
- [ ] Recording of the three request types producing different patterns

---

*Infinitra Studio · Week 7 · Mini-Project Spec (Advanced)*
