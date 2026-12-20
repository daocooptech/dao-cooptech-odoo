# AI Agents course — delivery roadmap

This is the execution checklist for the course work. Work is delivered in bounded
milestones; once a milestone meets its acceptance criteria, move to the next one.
Do not keep polishing a completed milestone unless a regression or security issue
blocks release.

## Main plan

| # | Workstream | Status | Exit condition |
|---|---|---|---|
| 1 | Audit Odoo version and website_slides interfaces | Done | Target Odoo version and integration points documented and verified |
| 2 | Course structure and learning design | Done | 14 modules, 20 labs, 6 projects mapped |
| 3 | Adapt learning materials | Done for initial course content | Course materials and lab briefs loaded |
| 4 | Integrate course into coop_education | Done, deployed in PR #1 | Course visible in public catalogue; 14 quizzes / 42 questions |
| 5 | Student labs, submissions, attempts and grading | Done in branch; awaiting Odoo runtime QA | Students submit work; each published lab has a trusted acceptance suite; scores and pass state are computed server-side |
| 6 | Isolated Python Runner | Implemented, not deployed | Runner runs only in dedicated VM with gVisor; end-to-end Odoo → Runner → trusted suite → score test passes |
| 7 | End-to-end course QA and release | Not started | Fresh install/update, all labs, quiz/progress, permissions, URLs, backup/rollback verified |

## Workstream 5 — bounded milestones

### 5.1 Student workflow and data model — implemented
- [x] Lab and attempt models, access rules, portal pages and submission history.
- [x] Submission ownership, attempt limits, source size limits and CSRF protection.
- [x] Server-side score calculation and detailed acceptance-check results.
- [x] A successful process exit alone does not award points or mark a lab passed.

### 5.2 Trusted grading framework — implemented in branch (20/20 harnesses; full QA next)
- [x] Versioned, server-controlled suite registry; student input cannot provide test code.
- [x] LAB-01 suite with eight deterministic checks.
- [x] Odoo validates suite response and calculates score.
- [x] LAB-02 suite: registered tool routing, typed argument forwarding, observation return, unknown tool rejection, and 9/10 fixture selection.
- [x] LAB-03 suite: reject unknown fields, enforce required fields/types/business rules, and prove invalid calls never reach the tool.
- [x] LAB-04 suite: classify errors, retry transient failures only, enforce retry ceiling, idempotency, and recovery threshold.
- [x] LAB-05 suite: persisted JSON plan, immutable goal, bounded in-progress tasks, completed-result validation, malformed-plan rejection.
- [x] LAB-06 suite: machine-first validation, critic input boundary, structured findings, two-iteration cap, machine gate.
- [x] LAB-07 suite: bounded context compaction with preserved decisions/tasks/facts and zero decision loss.
- [x] LAB-08 suite: completed episodic memory, relevance retrieval, bounded context and step-effect measurement.
- [x] LAB-09 suite: deterministic document index, source provenance, recall@30 and deletion regression.
- [x] LAB-10 suite: MCP JSON-RPC initialization, tool discovery, file read and canonical-path boundary checks.
- [x] LAB-11 suite: reranking, provenance preservation and citation validation.
- [x] LAB-12 suite: rootless sandbox policy, network/filesystem restrictions and resource limits.
- [x] LAB-13 suite: golden-set evaluation, Wilson interval and regression gate.
- [x] LAB-14 suite: trace/run ID propagation, span hierarchy and sensitive-attribute redaction.
- [x] LAB-15 suite: specialist role routing, supervisor budget, unavailable-role handling and baseline comparison.
- [x] LAB-16 suite: untrusted-content classification, injection scenarios, tool permissions and confirmation gate.
- [x] LAB-17 suite: budget stop, prompt-versioned cache and cost-per-success metric.
- [x] LAB-18 suite: prompt version loading, trace binding, changelog and golden-set release gate.
- [x] LAB-19 suite: deterministic canary selection, metric thresholds and rollback.
- [x] LAB-20 suite: 30-case failure taxonomy, diagnostic next steps and conservative unknown classification.
- [x] All 20 labs now have versioned trusted harnesses; complete integration QA remains.

**Definition of done for each lab:** assignment states exact student interface; suite runs in sandbox from a fixed allowlist; positive and negative cases are deterministic; Odoo validates every check ID and score; passing all required checks awards the configured points; partial scores follow the declared rubric; a passing process without acceptance checks earns zero.

## Workstream 6 — Runner

- [x] HTTP API, bearer authentication, request allowlist and execution limits.
- [x] Mandatory gVisor runtime and fail-closed behavior.
- [x] Network-disabled, read-only, non-root sandbox with resource limits.
- [x] Odoo cron integration and bounded concurrency.
- [x] LAB-01 harness invocation contract.
- [x] Add recovery for attempts left in running state for over 10 minutes; close as error without automatic re-execution.
- [x] Harden container cleanup on timeout, output overflow and unexpected pipe/read/wait errors; add unit tests.
- [ ] Verify actual Docker/gVisor timeout and output-limit cleanup on the dedicated Runner VM.
- [ ] Deploy Runner to a separate VPS (not the Odoo host) when available.
- [ ] Configure private connectivity and secrets outside Git.
- [ ] Run live gVisor integration tests and verify timeout/output-limit cleanup.

**Infrastructure decision:** until a second VPS is available, do not install Runner on the production Odoo host. Keep implementation and CI work moving without deploying an executor there.

## Workstream 7 — release verification

- [ ] Odoo 20 runtime module update and migration test on a backup/test database.
- [ ] Verify ASCII course URL and legacy URL behavior.
- [ ] Student/admin permission matrix and cross-user attempt isolation.
- [ ] Submit, execute, grade, retry, timeout and failure end-to-end scenarios.
- [ ] Verify progress, quiz completion and score display.
- [ ] Backup and rollback rehearsal; then obtain explicit approval before merge/deploy.

## Working rules

1. Work in milestone-sized batches, not endless micro-hardening.
2. Keep the current Odoo site untouched until explicit release approval.
3. Do not mark a lab passed from exit code alone.
4. Do not enable a suite before its assignment contract, tests and Odoo score mapping agree.
5. After a milestone passes CI, move on; revisit only for a concrete blocker or regression.
6. Keep CI to one cancellable run per feature-branch update.
