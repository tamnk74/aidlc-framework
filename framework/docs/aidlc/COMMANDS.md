# AI-DLC commands

Every command you can type to drive AI-DLC in a project, grouped by what you want to do.
Slash commands run inside Claude Code (`.claude/commands/`); scripts run in a terminal at the repo
root with Python 3.11+. Each slash command stops at every gate and asks before the next step.
`NNN` is a feature number (`001`) or its folder name (`001-order-refunds`).

## Where are we

| Command | What it does |
|---|---|
| `/aidlc` | Every feature: phase, next step, its owner and the next gate (read-only) |
| `/aidlc NNN` | One feature in detail: each step missing, draft or validated; stale artifacts; task drift |

## Decide what to build (product level, before a feature)

For a new product or anything with several features. One known feature skips this and starts with `/aidlc-new`.

| Command | What it does | Writes in `aidlc/product/` |
|---|---|---|
| `/aidlc-product <idea or initiative> [research\|prd\|epics\|roadmap]` | Runs the four steps below in order, one at a time, and leaves out those the question does not need | |
| `/aidlc-market <idea>` | Market research: users, what they do today, competitors, prices, size. Every finding has a source and says if it is a fact, a claim, an estimate or an inference; ends in go, no-go or learn more | `<initiative>/market-research.md` (`MF-n`) |
| `/aidlc-prd <idea or initiative>` | The PRD: problem, objectives with a baseline and a target, capabilities that each serve one, first release, out of scope, assumptions with their cheapest test | `<initiative>/prd.md` (`OBJ-n`, `CAP-n`) |
| `/aidlc-epics <initiative or a complex request>` | Epics and user stories, split by what a user can do; every Must capability covered; each epic becomes one feature | `<initiative>/epics.md` (`EP-n`, `EP-n.m`) |
| `/aidlc-roadmap [what changed]` | One ranked list of epics and backlog items: reach, impact, confidence, effort; now, next, later; a reason where the order departs from the score | `roadmap.md` |

Check any of them with `python3 .claude/skills/aidlc-product-requirements/scripts/product_check.py [--root <initiative>]`. The Product Owner approves
each document; none is a gate. Then `/aidlc-new <initiative>/EP-1` starts the first feature.

### Plan several initiatives by a date (a planning round)

Five steps with deadlines: draft PRD (`/aidlc-prd`), assessment, alignment, capacity, review. `/aidlc` shows the open round and what is late.

| Command | What it does | Writes in `aidlc/product/` |
|---|---|---|
| `/aidlc-planning [round] [<initiative> \| prd\|assess\|align\|capacity\|review]` | Sets up a round (deadlines, people, items), shows each item at each step, and runs the next one | `planning/<round>/round.md` |
| `/aidlc-assess <initiative>` | Preliminary technical assessment by the Architect: feasibility, complexity, options, dependencies, limits, effort as low, likely and high, start and go-live | `<initiative>/assessment.md` |
| `/aidlc-align <initiative>` | Agreement with the business owner: solution, MVP and scope, rules, priority, what each quarter delivers, open decisions. One line when already agreed | `<initiative>/alignment.md` |
| `/aidlc-capacity [round]` | Effort against each team's time after ongoing work and support; dependencies, milestones, proposed roadmap. An overbooked team fails | `planning/<round>/capacity.md` |
| `/aidlc-planning-review [round]` | Internal review: each item ready, ready with conditions or not ready | `planning/<round>/readiness.md` |

Check with `python3 .claude/skills/aidlc-planning-round/scripts/planning_check.py [--round <round>] [--step <step>] [--item <initiative>]`.

## Start and advance work

| Command | What it does |
|---|---|
| `/aidlc-fast <what you want \| NNN>` | Fast lane for one small, low-risk change: one page, one approval for G1 and G2, then tests, code and pre-review without a stop to G3 |
| `/aidlc-new <intent, or initiative/EP-n>` | Picks the lane, creates `aidlc/specs/NNN-slug/`, runs Phase 1 |
| `/aidlc-run NNN [small] [ui\|no-ui]` | Runs every step to the next gate (G1 or G2) and stops only for a round: the questions, the review of the draft, the design decisions. Type it again to continue |
| `/aidlc-next NNN [go]` | Runs the next step as its owning role, then stops; type it again to continue |
| `/aidlc-fix <DEF-nnnn or a bug>` | Bug-fix lane: failing test tagged with the DEF or criterion ID → fix → G3 |
| `/aidlc-cr NNN <change and why>` | Change a frozen spec (after G2): impact list first, then a person decides |

Lanes (chosen by `/aidlc-new`, framework section 9): **feature**, **small change**, **bug fix**,
**spike**, **change request**, **security fix**.

## Run a phase

| Command | Phase | Runs |
|---|---|---|
| `/aidlc-analyze NNN [step] [what to revise]` | 1 Analyze | step by step (`extract`, `synthesize`, `requirements`, `risks`, `gaps`, `validate`, `stories`, `brief`): gather and extract → synthesis → requirements → risks → gaps and questions → human review and stakeholder validation → stories and units → Requirements Brief → G1 |
| `/aidlc-ideate NNN [decisions\|design\|architecture\|test\|spec\|plan\|check]` | 2 Ideate | decisions first, then design track (UI only), architecture track (with threat model), test track, one spec per unit, the task plan, the check → G2 |
| `/aidlc-develop NNN [T-nnn]` | 3 Develop | one ticket: plan (a person approves) → tests first → build → review at the tier → G3 → delivery report |
| `/aidlc-launch NNN [test\|ops]` | 4 Launch | release candidate, assurance, test execution, release readiness → G4; pipeline, data steps, release plan, rehearsed rollback, preview ring → G5; main ring, launch check |
| `/aidlc-curate [NNN] [signals\|incident\|learn\|upkeep\|review]` | 5 Curate | signals against the baseline; incident: triage → mitigate → root cause → fix → post-incident review; rules and skills with evals; instruction file and docs; debt; review → backlog → next intent |

## Phase 1 Analyze, one task at a time

| Command | Task | Writes |
|---|---|---|
| `/aidlc-extract NNN <files, URLs, connector refs, backlog IDs or pasted text>` | Requirements extraction: classify each source before a tool reads it, then pull explicit requirements, implicit needs and conflicts, with priority as heard and the quoted source line | `inception/sources.md` (`SRC-nn`), `extracted.md` (`EX-nnn`) |
| `/aidlc-synthesize NNN [question]` | Research synthesis: themes weighed by independent sources, contradictions with who decides, evidence gaps, and comparisons of approaches against our own requirements | `inception/research-synthesis.md` (`TH-n`, `CON-n`) |
| `/aidlc-risks NNN [top N]` | Risk identification: technical, dependency, blocker, security and schedule risks, each with likelihood, impact, owner and mitigation, ranked | `RK-nn` in `requirements.md` |
| `/aidlc-questions NNN [for <stakeholder>]` | Find the clarifying questions you missed: every role's perspective plus a fresh-context analyst sub-agent; ranked, with owners and defaults | a round in `questions.md`, `OQ-n` rows |
| `/aidlc-gaps NNN` | Gap analysis: lint (vague words, missing numbers, sources, dangling IDs), 14 lenses, questions to ask before design, assumptions to validate, ambiguity against the 10% target | `inception/gap-analysis.md` (`GAP-nn`), `OQ-n`, `A-n` |
| `/aidlc-validate NNN [stakeholder]` | Human review (strike what the sources do not support), read-backs to each stakeholder, conflicts resolved as decisions by a named person | `inception/validation.md` (`DEC-n`) |
| `/aidlc-brief NNN` | Write the Requirements Brief: problem, users, Given/When/Then criteria, constraints, open questions, risks; the PO signs it at G1 | `inception/requirements-brief.md` |

Each one stops for the person where a decision is theirs. `/aidlc-analyze NNN` runs them in order.

## Phase 2 Ideate, one task at a time

Ideate turns the signed-off brief into a plan an agent can execute: a design note with the rejected
alternatives, an ADR per significant decision, the API and data contract, and one spec per unit. In the
order the guide's workflow runs them:

| Command | Guide step | What it does |
|---|---|---|
| `/aidlc-decisions NNN` | 1 Read the brief, list the decisions | Every decision the brief leaves open, as `D-n` in `construction/design-note.md`, with what drives it and whether it is Tier 3 or needs an ADR |
| `/aidlc-options NNN [D-n]` | 2 Generate alternatives | Two or three viable options per decision (trade-offs, failure modes, why each is rejected); a fresh-context critic argues against the favourite |
| `/aidlc-adr NNN D-n <choice and why>` | 3 Choose and record | Writes the person's choice (`Chosen by:`) and the ADR, `proposed` until the Architect accepts it |
| `/aidlc-breakdown NNN [split\|spikes\|sequence\|tasks\|check]` | Break down a complex technical change | Components with one owner per piece of data and the seams between them, spikes for what nobody knows, an order in which every step leaves the system working, then tasks per step. Says so when the work is simple enough to skip it |
| `/aidlc-spike NNN <question \| SPK-n>` | Answer what nobody knows | One question with a pass mark and a time box, a throwaway experiment, the evidence and what the answer changes in `construction/spikes.md` |
| `/aidlc-direction NNN [the look so far]` | Choose a look (only with no design system) | Two or three visual directions from the product's own subject, each on the same real screen, contrast checked in every theme; the person's choice becomes `design-hub/` tokens and rules |
| `/aidlc-prototype NNN <question>` | 4 Prototype where users are involved | Throwaway clickable variants side by side, the project's design tokens only, WCAG 2.2 AA; then `P-nn findings <notes>` records what users showed and what the PO decided |
| `/aidlc-critique NNN [SCR-nnn] \| build <url>` | Judge the screens | A fresh-context critic walks the key journeys on the rendered screens; at most twelve ranked findings (`DC-n`) in `design/critique.md`, each decided by the Designer |
| `/aidlc-diagram NNN\|system <kind> [subject]` | Architecture diagrams | Context, container, sequence, dataflow, state or ER in Mermaid, drawn from the code; new elements marked and traced |
| `/aidlc-contract NNN [UOW-n]` | 5 Draft the contract | Domain model and `openapi.yaml` with the fields the project's contract rules require (operation kind, request schema, error codes, safety fields, examples), for a human review before code |
| `/aidlc-spec NNN UOW-n` | 6 Write the spec | Goal, files, interfaces, criteria with test cases, safety rules, out of scope, done-when: buildable without a conversation |
| `/aidlc-ideate-check NNN` | Validate against Analyze | Every Ideate checker, the end-to-end trace, and the critic looking for requirements not met, contradicted, invented or assumed |

Then `/aidlc-ideate NNN plan` slices the specs into tasks, and `/aidlc-gate G2 NNN` freezes the spec.

## Phase 3 Develop, one task at a time

Develop turns the approved spec and contract into merged, tested code, in batches small enough for a person
to review properly. Each ticket hands over a ticket contract, a plan a person approved before any code, a
risk-tiered review, and tests of every criterion. In the order the guide's workflow runs them:

| Command | Guide step | What it does |
|---|---|---|
| `/aidlc-tickets NNN [UOW-n]` | 1 Slice the spec into tickets | Thin slices that merge and revert alone, each a contract in `construction/tickets/T-nnn.md`: Given/When/Then criteria with the test level each needs, data touched, risk tier, flag, rollback |
| `/aidlc-plan NNN T-nnn` | 3 Plan first, then approve | The agent reads the repo and writes `construction/plans/T-nnn.md` (files with tiers, interfaces, migrations, test surface, blast radius, rollback, agent and lane), then **stops for a person's approval** |
| `/aidlc-tests NNN T-nnn` | 4 Tests from the criteria | Unit, int, contract or e2e tests per criterion, named with its ID; the failing run is recorded before any implementation |
| `/aidlc-build NNN T-nnn [--unattended]` | 2 Pick the agent and lane, 5 Implement in a small batch | Attended in the conversation, or the `aidlc-coder-agent` in its own worktree for Tier 1-2 work; until green; commits name the ticket and the model; under the size cap |
| `/aidlc-ui-review [NNN T-nnn \| files]` | Before the review, when a screen changes | A script on the changed lines, then the running app by keyboard, at three widths and zoomed; what could not be tried is `not measured` |
| `/aidlc-review NNN T-nnn` | 6 Review at the tier | The change's tier from its paths, the AI pre-review, the mutation gate on Tier 3, and the review record a person who did not write it fills in |
| `/aidlc-mutate NNN T-nnn` or `<file>` | Exit criterion: mutation gate | Breaks a critical module's logic on purpose, in a temporary copy, and checks the tests notice |
| `/aidlc-develop-check NNN T-nnn` | Entry and exit criteria | Every Develop checker, then the G3 evidence pack |
| `/aidlc-refactor <target> [goal]` | Refactoring | Behaviour-preserving: tests green before and after, a plan the person agrees to, no assertion touched |
| `/aidlc-debug <error>` | Debugging | From the error, stack trace and code flow to a root cause and a failing test; then `/aidlc-fix` |
| `/aidlc-explain <target>` | Explain unfamiliar code | What it does, how, the call path, the data and the safety rules it enforces; read-only |

Then `/aidlc-gate G3 NNN T-nnn`, and the merge when the person asks for it.

## Phase 4 Launch, one task at a time

Launch carries merged work the last distance to users and hands over proof that the release is safe to run
and safe to undo. The release candidate (RC) is the feature branch; the canary is a preview instance you run; production is
the main branch after the merge, then an optional version tag that builds the image (the exact rings are
the project's choice). Evidence lives in `operations/release/`. In the order the guide's workflow runs them:

| Command | Guide step | What it does |
|---|---|---|
| `/aidlc-rc NNN` | 1 Collect the merged work | The manifest (commits, tickets, tiers, flags, rollbacks, G3 and reviews), draft release notes, rollout flags; checks the entry criteria |
| `/aidlc-assure NNN` | 2 Verify the integrated build | Full suite on the checked-out RC (the project's check, integration and e2e commands, scans), mutation re-check on touched critical modules, a fresh-context critic; each gap becomes one new test: failing → `DEF` for Develop, passing → kept |
| `/aidlc-migration NNN` | 3 Plan data and infrastructure steps | local state files, flag names, volumes and schemas: expand → backfill → switch → contract, reversible or irreversible (backup, rehearsal, a person's decision) |
| `/aidlc-pipeline <ci\|release\|docker\|compose> <change>` | CI/CD and deployment scripts | Writes or optimizes a workflow, a Dockerfile or compose file, least privilege, no AI deploy path; a person reads it before it takes effect |
| `/aidlc-release-plan NNN` | 4 Write the Release Plan | What ships behind which flag, the rings, the signals to widen or roll back, who pulls the trigger, the rollback path |
| `/aidlc-rollback NNN [rehearse\|runbook]` | Rollback procedures | Reverts the release in a throwaway worktree and runs the tests on it; or writes the rollback runbook |
| `/aidlc-rollout NNN [preview\|main\|image]` | 5 Release progressively | Ring by ring with a smoke check between; you restart each instance, merge and tag |
| `/aidlc-smoke <port> [NNN ring]` | 6 Validate the release | Read-only smoke and health checks on an instance you started (UI, authentication, routes, no secrets), recorded per ring |
| `/aidlc-flags [NNN]` | Stale flags are debt | Rollout flags with owner, removal date and state; a removal ticket for each flag fully on |
| `/aidlc-metrics [weeks]` | What to measure | Deployment frequency, change failure rate, mutation score, cycle time ticket to production |
| `/aidlc-strict [on\|off]` | Nothing, or on or off | Turns strict mode on or off, or says whether it is on and where it was set |
| `/aidlc-launch-check NNN` | Entry and exit criteria | Every Launch checker, then the G4 and G5 packs |

Then Curate, once the main ring is validated and the flag is fully on.

## Phase 5 Curate, one task at a time

Curate runs the release, learns from it and feeds the next cycle. Where there is no hosted
service, the signals are your own instance's logs, the defects
you report and the repo's history; records across features live in `aidlc/curate/`. In the order of the
guide's workflow:

| Command | Guide step | What it does |
|---|---|---|
| `/aidlc-dashboard [--log file]` | Dashboards and alerts against the baseline | Every Curate signal on one page (`aidlc/curate/dashboard.md`): log anomalies, delivery, bug escape, learn loop, debt, exit checks |
| `/aidlc-logs <file>` | Log analysis | Error rate, p95 and new codes per route against `aidlc/curate/baseline.json`; route templates and codes only, never values |
| `/aidlc-triage <file> <time> "<symptom>"` | 1 An alert fires, the agent triages (read-only) | The triage agent ranks the recent commits behind the failing routes and lists mitigations; a draft in `aidlc/curate/triage/` |
| (you) | 2 A human confirms and mitigates | Flag off, `git revert`, the previous image, or switching the feature off; you run it |
| `/aidlc-rca <triage\|PM>` | 3 Root cause: the agent traces, the human accepts | The cause at file:line with the commit and the missing check; `Root cause accepted by:` only on your words |
| `/aidlc-fix <DEF>` | 4 The fix goes through the normal pipeline | Bug-fix lane: failing test first, review at its tier, Launch |
| `/aidlc-pir <PM\|NNN>` | 5 Post-incident review with the AI checklist | Which agent, which model, what review missed, what a human verified; typed actions; `pir_check.py` |
| `/aidlc-learn <DEF\|PM\|metrics>` | 6 Findings become rules or skills, with evals | A learned review rule `LR-n` with bad/good fixtures, proposed until you accept it; recurrence per defect class |
| `/aidlc-skillify <task>` | 6 A repeated task becomes a skill | A skill with `Learned from:` and `evals/` |
| `/aidlc-docs [--base ref]` | 7 Runbook and doc updates, checked by a human | README, docs and runbook against the code; you check the diff |
| `/aidlc-instructions [check\|review]` | Keep the instruction file alive | Every name it cites exists, the safety contract copies agree, stale corrections; the scheduled review |
| `/aidlc-debt` | Technical debt | `DEBT-n` from evidence, ranked by risk tier; you pick what enters the backlog |
| `/aidlc-perf <file>` | Performance suggestions from metrics | Slow routes from the logs, the cause in the handler, a ticket only if you want one |
| `/aidlc-metrics [weeks]` | What to measure | Change failure rate, bug escape rate, cycle time and the defect-fix tail, agent share |
| `/aidlc-curate-check` | Exit criteria | Post-incident reviews, learned rules, instruction file, docs (`curate_dashboard.py --check`) |

Then 8: the backlog items you pick, with their evidence, go to `docs/aidlc/improvement-backlog.md`, and the top
one becomes `/aidlc-new <item>`: back to Analyze.

## Gates

| Command | What it does |
|---|---|
| `/aidlc-gate G1 NNN` | Requirements signoff pack (Product Owner) |
| `/aidlc-gate G2 NNN [UOW-n]` | Spec freeze pack: decisions, contracts (with the project's safety fields), unit specs, diagrams, prototypes, test cases, tasks, threats, design trace (Architect, PO, QA lead, Design lead for UI) |
| `/aidlc-gate G3 NNN [T-nnn, PR]` | Code review pack: ticket, plan approved before code, tests first at each level, size cap and trailers, review at the tier, mutation gate (Tier 3), diff guard, criteria covered by tests (a person who did not write it) |
| `/aidlc-gate G4 NNN` | Release readiness pack (PO, QA lead): the manifest, full suite on this RC, mutation re-check, gaps closed, the QA recommendation |
| `/aidlc-gate G5 NNN` | Deployment approval pack (in a one-person project, the owner asking for the merge): pipeline least-privilege and read by a person, data steps, rollback rehearsed on this RC, preview ring validated |

A gate row is written in `gates.md` only when the named person says they approve (R4).

## Install and adopt

The framework installs into any project from the `aidlc-framework` package (its installer's `install` command). Then:

| Command | What it does |
|---|---|
| `/aidlc-repo-knowledge [path] [--db VAR \| --dump f.sql \| --sqlite f.db] [scan\|db\|tech\|business\|check]` | Turn any repository, and optionally its databases, into a knowledge hub: generated technical pages plus draft business pages with evidence, for the owners to review |
| `/aidlc-adopt [scan]` | Scan for wording, risk tiers, commands and checkers that do not yet match this project and retarget them, file by file |

## Skills you can ask for by name

Each skill also runs when you describe the work ("write test cases for 001"). Skills by phase:

| Phase | Skills |
|---|---|
| 1 Analyze, product level | `aidlc-market-research`, `aidlc-product-requirements`, `aidlc-epic-breakdown`, `aidlc-roadmap-priorities`; planning round: `aidlc-planning-round`, `aidlc-technical-assessment`, `aidlc-business-alignment`, `aidlc-capacity-check` |
| 1 Analyze | `aidlc-requirements-extraction`, `aidlc-research-synthesis`, `aidlc-requirements-analysis`, `aidlc-risk-identification`, `aidlc-gap-analysis`, `aidlc-question-sweep`, `aidlc-stakeholder-validation`, `aidlc-requirements-brief` |
| 2 Ideate, decisions | `aidlc-design-decisions` (with the `aidlc-design-critic-agent` sub-agent), `aidlc-adr-records` |
| 2 Ideate, design | `aidlc-design-brief`, `aidlc-visual-direction` (only with no design system), `aidlc-prototype`, `aidlc-screen-specs`, `aidlc-html-design`, `aidlc-design-critique`, `aidlc-design-traceability`; `design-hub-tokens`, `design-hub-html-builder`, `design-hub-review`, `design-hub-figma-sync` (only with a design system) |
| 2 Ideate, architecture | `aidlc-architecture-design`, `aidlc-technical-breakdown`, `aidlc-spike` and `aidlc-build-sequence` (complex work only), `aidlc-diagrams`, `aidlc-domain-api-design` (plus the project's contract check, if its profile provides one), `aidlc-threat-model` |
| 2 Ideate, spec, test and plan | `aidlc-agent-spec`, `aidlc-test-strategy`, `aidlc-test-case-design`, `aidlc-task-breakdown` |
| 3 Develop | `aidlc-ticket-contract`, `aidlc-task-plan`, `aidlc-tdd-acceptance`, `aidlc-agent-run`, `aidlc-task-implementation`, `aidlc-ui-quality` (when a screen changes), `aidlc-code-review`, `aidlc-mutation-gate`, `aidlc-tier-review`, `aidlc-delivery-report` |
| 4 Launch | `aidlc-release-candidate`, `aidlc-release-assurance`, `aidlc-test-execution`, `aidlc-release-readiness`, `aidlc-pipeline-change`, `aidlc-state-migration`, `aidlc-observability-slo`, `aidlc-deployment-plan`, `aidlc-release-validation`, `aidlc-delivery-metrics` |
| 5 Curate | `aidlc-log-analysis`, `aidlc-incident-response` (with the `aidlc-triage-agent` sub-agent), `aidlc-learn-loop`, `aidlc-instruction-review`, `aidlc-living-docs`, `aidlc-tech-debt`, `aidlc-delivery-metrics`, `aidlc-observability-slo`, `aidlc-retrospective`, `aidlc-ops-feedback-loop` |
| Any time | `aidlc-fast-lane` (small changes), `aidlc-adopt` (after install), `aidlc-workflow-status` (orchestrator), `aidlc-change-request`, `aidlc-knowledge-hub`, `aidlc-repo-knowledge`, `aidlc-business-knowledge`, `aidlc-audit` |

## The framework itself

| Command | What it does |
|---|---|
| `/aidlc-audit [collect\|report\|review] [NNN]` | Tokens, cost and time per skill run from Claude Code's transcripts, findings against the `[audit]` limits, and a framework review with owned actions (AR-n) |

## Terminal: orchestrator scripts

`S=.claude/skills/aidlc-workflow-status/scripts`

| Command | Answers |
|---|---|
| `python3 $S/aidlc_status.py [--root NNN] [--worktrees]` | Where is each feature, and what is next? `--worktrees`: also the features in other git worktrees, and which wait for a person |
| `python3 $S/aidlc_gate.py G1..G5 --root NNN [--scope ...] [--base main]` | Is this gate ready to present? One evidence table; exit 1 on a FAIL; never writes the log. `G4 NNN` works too. G3 without a ticket in `--scope` checks every finished task that no G3 row names |
| `python3 $S/aidlc_gate.py all --root NNN` | Which gates up to G4 are still open, and what needs attention in each? One page |
| `python3 $S/aidlc_gate.py merge [--base origin/main] [--strict]` | What do the features this branch touches still lack? Informs; in strict mode it exits 1 when product code lacks a gate; `--strict` exits 1 when anything is missing |
| `python3 $S/aidlc_trace.py --root NNN [--id US-004.2] [--gaps-only]` | Is every criterion and NFR covered end to end? `--id`: everything that cites one ID |
| `python3 $S/aidlc_run.py plan --root NNN` | What does a run do now, and where does it stop? |
| `python3 $S/aidlc_metrics.py [--root NNN]` | How did the cycles go, in numbers? |
| `python3 $S/aidlc_doctor.py [--scope framework\|specs\|all]` | Are the framework files and the specs consistent? |
| `python3 $S/lane_check.py [--base main] [--head HEAD] \| --merged` | Which commits with product code are in no lane, on this branch or already on the default branch? Exit 1 when there are any |
| `python3 $S/aidlc_config.py strict` | Is strict mode on, and where was it set? On: no approval in advance, no merge of product code that lacks a gate |
| `python3 $S/aidlc_config.py validate \| show \| get <key> \| new-feature <slug> --title "..." \| next` | What does `aidlc/config.toml` say; create the next feature folder; which feature, ADR and port numbers are free in every worktree and branch |

## Terminal: per-skill checkers

| Script (under `.claude/skills/`) | Checks |
|---|---|
| `aidlc-requirements-extraction/scripts/source_check.py --root NNN` | every source classified; every extracted statement quotes a registered source; implicit needs name their origin; themes are as strong as their sources; decided contradictions have a DEC; no secrets copied |
| `aidlc-risk-identification/scripts/risk_check.py --root NNN [--top 5]` | risk values, owners, mitigations for high risks, open blockers, cited IDs resolve; prints the top N |
| `aidlc-gap-analysis/scripts/gap_check.py --root NNN` | vague or unmeasured requirements, FR sources, dangling IDs, gaps routed, unvalidated assumptions, ambiguity |
| `aidlc-requirements-brief/scripts/brief_check.py --root NNN [--validation]` | decisions have a decider and date; the brief has every section, every Must story and criterion, every open question and high risk; no sign-off without an approved G1 row |
| `aidlc-tdd-acceptance/scripts/ac_test_coverage.py` | every acceptance criterion is named by a test |
| `aidlc-fast-lane/scripts/change_check.py --root NNN [--require-approved] [--base main]` | the fast-lane page: complete, small, Tier 1-2; approved as it now reads; the diff stays on it |
| `aidlc-ticket-contract/scripts/ticket_check.py --root NNN --ticket T-nnn [--entry] \| --all` | criteria copied word for word with a test level; data classes; tier not below its files; flag and rollback; no criterion left out of every ticket |
| `aidlc-task-plan/scripts/plan_check.py --root NNN --ticket T-nnn [--require-approved] [--base main]` | every criterion in the test surface at its level; tiers; a person approved before the first code commit; the diff stays inside the plan |
| `aidlc-tdd-acceptance/scripts/test_first.py record-red\|record-green\|check --root NNN --ticket T-nnn` | the tests failed before the code (recorded), then passed; each criterion has a test at its level |
| `aidlc-agent-run/scripts/batch_check.py --root NNN --ticket T-nnn --base main` | off main; under the size cap; every commit names its model and a ticket that exists and was still open when the change began. On a branch with several tickets, or after the merge, it counts the ticket's own commits |
| `aidlc-tier-review/scripts/tier_check.py [--root NNN --ticket T-nnn --review] --base main` | the change's tier per file; the review record ticks the checklist to that tier, signed by a person who did not write it |
| `aidlc-tier-review/scripts/pr_review_check.py [--pr 42] [--base main]` | the approval on the GitHub pull request: by a person with write access who did not write the change, on the code as it is now (`[review] source = "pull_request"`) |
| `aidlc-mutation-gate/scripts/mutation_check.py --root NNN --ticket T-nnn --base main [--verify] \| --files <f> [--tests <t>]` | the tests of each critical (Tier 3) module touched kill enough mutants; run in a temporary copy; a test file that cannot be run fails the check |
| `aidlc-ui-quality/scripts/ui_check.py [--base main] [file or folder ...]` | UI code: missing alt, labels, names and `lang`, removed focus, blocked zoom or paste; warns on motion, click handlers on plain elements, colours that are no token |
| `aidlc-code-review/scripts/diff_guard.py [--base main] [--commits SHA ...]` | the diff: secrets, debug leftovers, untraced TODOs, missing tests |
| `aidlc-test-case-design/scripts/tc_check.py` | every Must criterion and NFR has a test case; the ten situations that are often missed have a case or a reason |
| `aidlc-task-breakdown/scripts/tasks_check.py`, `aidlc-task-implementation/scripts/tasks_tool.py` | tasks trace to stories; a task's context |
| `aidlc-design-decisions/scripts/decisions_check.py --root NNN` | every decision has two real options, a reason per rejection, a person's choice and its ADR; Tier 3 has a threat model |
| `aidlc-technical-breakdown/scripts/breakdown_check.py --root NNN` | one owner per piece of data, no dependency cycle, a seam with a contract and failure behaviour per dependency; every component in a step, every step checkable and undoable, every step with tasks in order |
| `aidlc-technical-breakdown/scripts/cochange.py [folder ...] [--since "12 months ago"]` | nothing: it lists the files that keep changing in the same commit, to find coupling before a split |
| `aidlc-spike/scripts/spike_check.py --root NNN` | every spike has a question, a pass mark, a time box and something that waits for it; every answer has evidence; no decision chosen before its spike is answered |
| `aidlc-diagrams/scripts/diagram_check.py <file.md>` | every file, route and ID a diagram names exists, or is marked `(new)` |
| `aidlc-prototype/scripts/prototype_check.py <folder> --root NNN` | tokens only, basic accessibility, no network, two or more variants, a named question |
| `aidlc-visual-direction/scripts/direction_check.py --root NNN \| --tokens design-hub/tokens.json` | every colour pair meets its contrast in every theme; two or three directions with a reason and a cost; a person chose |
| `aidlc-design-critique/scripts/critique_check.py --root NNN [--file qa/design-critique.md]` | every screen seen, every finding evidenced, no blocker or major left undecided |
| `aidlc-domain-api-design/scripts/openapi_check.py` | every API operation names its story (`x-story`) |
| `aidlc-agent-spec/scripts/spec_check.py --root NNN --unit UOW-n` | the spec is buildable: files exist or are new with tests, every criterion, chosen decisions, no open questions |
| `aidlc-threat-model/scripts/threat_check.py` | every threat has a mitigation proven by a test case or task |
| `aidlc-design-traceability/scripts/design_trace.py` | every criterion maps to a screen element (`data-ac`) |
| `aidlc-test-execution/scripts/results_tool.py` | test results and defects |
| `aidlc-release-readiness/scripts/release_gate.py`, `aidlc-deployment-plan/scripts/predeploy_check.py` | release and pre-deploy gates |
| `aidlc-release-candidate/scripts/release_manifest.py build\|check --root NNN [--base v1.2.0]` | the release's commits, tickets, tiers, flags, rollbacks, G3 rows and reviews; rollout flags owned, dated and removed |
| `aidlc-release-assurance/scripts/assurance_run.py --root NNN [--mutation] [--dry-run]`, `assurance_check.py --root NNN` | the full suite on the checked-out RC, mutation re-check with new survivors; every gap a test, failing ones a defect |
| `aidlc-pipeline-change/scripts/pipeline_check.py [--root NNN --base main]` | workflows, Dockerfile, compose: least privilege, no AI deploy path, pinned versions, non-root, 127.0.0.1, read-only mounts; changes read by a person |
| `aidlc-state-migration/scripts/migration_check.py --root NNN` | data steps labelled, expand before contract, irreversible ones backed up, rehearsed and decided |
| `aidlc-deployment-plan/scripts/rollback_rehearse.py --root NNN [--verify]` | the release's revert applies cleanly, gives back the base and passes the tests (in a throwaway worktree) |
| `aidlc-release-validation/scripts/smoke.py --url <instance url> [--root NNN --ring preview --record]` | read-only smoke and health checks on a running instance (the token comes from an environment variable named in the script's usage) |
| `aidlc-delivery-metrics/scripts/delivery_metrics.py [--weeks 12]` | deployment frequency, change failure rate, mutation score, cycle time, bug escape rate, defect fix time, agent share |
| `aidlc-delivery-metrics/scripts/curate_dashboard.py [--log file] [--write] [--check]` | every Curate signal on one page; `--check`: the Curate exit criteria |
| `aidlc-log-analysis/scripts/log_scan.py <log> [--since 24h] [--save-baseline]` | per-route error rate, p95 and codes against the baseline; anomalies |
| `aidlc-incident-response/scripts/incident_triage.py --log <log> --at <time> [--write]` | an incident's log anomalies, the recent commits behind the failing routes, flags, mitigations |
| `aidlc-incident-response/scripts/pir_check.py [--pm file]` | post-incident reviews: AI section, root cause accepted by a person, typed actions, real LR-n |
| `aidlc-learn-loop/scripts/rule_eval.py [--diff main] [--rule LR-n]` | learned rules' fixtures behave; hits in a diff (active fail, proposed warn) |
| `aidlc-learn-loop/scripts/learn_metrics.py` | recurrence per defect class before and after its rule; candidates; learned skills have evals |
| `aidlc-instruction-review/scripts/instruction_check.py [--strict]` | every name the instruction files cite exists; copies agree; review cadence |
| `aidlc-living-docs/scripts/doc_drift.py [--base main]` | README, docs and runbook against USAGE, scripts, routes and env; user-visible changes without a README change |
| `aidlc-tech-debt/scripts/debt_scan.py [--out aidlc/curate/debt.md]` | technical debt from evidence, ranked by risk tier |
| `aidlc-change-request/scripts/cr_tool.py impact\|check` | what a change request touches |
| `aidlc-adr-records/scripts/adr_new.py aidlc/specs/system/adr "Title" [--status proposed]` | a new ADR; `--reindex` rebuilds the index |
| `aidlc-incident-response/scripts/postmortem_new.py`, `aidlc-retrospective/scripts/retro_new.py`, `aidlc-ops-feedback-loop/scripts/feedback_triage.py` | Curate records |
| `aidlc-delivery-report/scripts/bolt_report.py` | bolt progress |
| `aidlc-audit/scripts/audit.py collect\|report\|review` | the framework's own cost and findings |

## Terminal: knowledge hub

`KB=.claude/skills/aidlc-knowledge-hub/scripts/kb_build.py`

| Command | What it does |
|---|---|
| `python3 $KB build` | regenerate `aidlc/knowledge/generated/` from the code, and the index |
| `python3 $KB check` | what CI runs: fails if a generated page is out of date or a page is broken |
| `python3 $KB stale` | curated pages whose sources changed after they were reviewed |
| `python3 $KB context --role po\|designer\|architect\|developer\|qa\|ops [--topic cloud] [--full]` | the reading path for a role |
| `aidlc-repo-knowledge/scripts/repo_scan.py summary\|scan --repo <path>` | what any repository is made of: stack, routes, screens, entities, value sets, messaging, env names, infra, CI |
| `aidlc-repo-knowledge/scripts/db_schema.py introspect --env VAR \| from-dump f.sql \| from-sqlite f.db --name main` | a database's structure, keys, CHECK rules, enums and comments as `sources/db/<name>.json`; catalog queries in a read-only session, never rows |
| `aidlc-repo-knowledge/scripts/repo_pages.py preview --repo <path>` | the `generic` profile's pages without a hub |
| `aidlc-business-knowledge/scripts/biz_mine.py --repo <path>` | business evidence: lifecycles, limits, validations, refusals, roles, schedules, test titles, DB comments |
| `aidlc-business-knowledge/scripts/biz_check.py --repo <path> [--glossary f.md] [--strict]` | business pages: every rule's evidence resolves, confidence set, no draft claiming review; coverage and questions for the PO |

## Terminal: the framework's own tests

| Command | What it does |
|---|---|
| `python3 .claude/skills/aidlc-workflow-status/tests/test_aidlc_scripts.py` | the orchestrator scripts' own tests |
| `python3 .claude/skills/aidlc-workflow-status/tests/test_ideate_scripts.py` | the Phase 2 Ideate checkers' tests (needs PyYAML) |
| `python3 .claude/skills/aidlc-workflow-status/tests/test_develop_scripts.py` | the Phase 3 Develop checkers' tests |
| `python3 .claude/skills/aidlc-workflow-status/tests/test_lane_scripts.py` | lanes, delegated gates, feature numbers, unpriced audits and the mutation runner |
| `python3 .claude/skills/aidlc-workflow-status/tests/test_run_scripts.py` | what five apps built in one go showed to be wrong: merged and mixed branches, a missing base, an empty release, false alarms |
| `python3 .claude/skills/aidlc-workflow-status/tests/test_field_scripts.py` | what a real project showed to be wrong: tables, red runs, specs after the build, empty features, forked sessions, the commit check |
| `python3 .claude/skills/aidlc-workflow-status/tests/test_launch_scripts.py` | the Phase 4 Launch checkers' tests |
| `python3 .claude/skills/aidlc-technical-breakdown/tests/test_breakdown_scripts.py` | the breakdown, spike and sequence checks, against the examples printed in those skills |
| `python3 .claude/skills/aidlc-knowledge-hub/tests/test_kb_build.py` | the knowledge hub's tests |
| `python3 .claude/skills/aidlc-repo-knowledge/tests/test_repo_knowledge.py` | the repository and database readers and the `generic` profile |
| `python3 .claude/skills/aidlc-business-knowledge/tests/test_business_knowledge.py` | the business evidence miner and checker |
