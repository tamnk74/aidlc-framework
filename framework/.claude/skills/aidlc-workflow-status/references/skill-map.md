# AI-DLC skill map

Rules, gates and IDs are in `framework.md`. Paths are relative to the feature folder `aidlc/specs/NNN-slug/`; ADRs and the product glossary are in `aidlc/specs/system/`.

| Phase | Role | Skill | Reads | Writes |
|---|---|---|---|---|
| 1 Analyze · product level | Product Owner | aidlc-market-research | the web, reviews, own analytics and support | aidlc/product/<initiative>/market-research.md (SRC-nn, MF-n) |
| 1 Analyze · product level | Product Owner | aidlc-product-requirements | market research, README, knowledge hub, improvement backlog | aidlc/product/<initiative>/prd.md (OBJ-n, CAP-n) |
| 1 Analyze · product level | Product Owner | aidlc-epic-breakdown | prd.md, or a complex request | aidlc/product/<initiative>/epics.md (EP-n, EP-n.m); each epic becomes a feature |
| 1 Analyze · product level, 5 Curate | Product Owner | aidlc-roadmap-priorities | every epics.md, improvement backlog | aidlc/product/roadmap.md |
| 1 Analyze · product level | Product Owner | aidlc-planning-round | deadlines, people and items from the Product Owner; every document below | aidlc/product/planning/<round>/round.md, readiness.md |
| 1 Analyze · product level | Architect + Product Owner | aidlc-technical-assessment | prd.md, knowledge hub, code and contracts of the systems it touches | aidlc/product/<initiative>/assessment.md |
| 1 Analyze · product level | Product Owner + business owner | aidlc-business-alignment | prd.md, assessment.md | aidlc/product/<initiative>/alignment.md |
| 1 Analyze · product level | Product Owner + delivery manager + Architect | aidlc-capacity-check | round.md, every assessment.md and alignment.md, team numbers from people | aidlc/product/planning/<round>/capacity.md |
| 1 Analyze | Analyst | aidlc-requirements-extraction | conversations, emails, notes, tickets, docs and code (governed access), Curate backlog, outside constraints | inception/ sources.md (SRC-nn, classification), extracted.md (EX-nnn, quoted) |
| 1 Analyze | Analyst | aidlc-research-synthesis (two or more sources) | sources, extracted statements, knowledge hub | inception/research-synthesis.md (TH-n, CON-n) |
| 1 Analyze | Analyst | aidlc-requirements-analysis | business intent, existing code/docs, synthesis | inception/ intent, questions, requirements, glossary, user-stories, units-of-work |
| 1 Analyze | Analyst (+ analyst sub-agent) | aidlc-question-sweep | inception/, README, project rules | new round in questions.md, OQ-n rows |
| 1 Analyze | Analyst | aidlc-risk-identification | requirements, tech stack, project rules, Curate evidence | risk register RK-nn in requirements.md |
| 1 Analyze | Analyst | aidlc-gap-analysis | inception/, README, code | inception/gap-analysis.md (GAP-nn), OQ-n, A-n |
| 1 Analyze | Analyst + PO | aidlc-stakeholder-validation | inception/, stakeholders' replies | inception/validation.md (struck items, read-backs, DEC-n) |
| 1 Analyze | Analyst; PO signs | aidlc-requirements-brief | inception/, validation.md | inception/requirements-brief.md; signed at G1, hand-off to Ideate |
| 2 Ideate · decisions | Architect (+ design critic sub-agent) | aidlc-design-decisions | inception/, system/adr/, CLAUDE.md safety rules | construction/design-note.md (D-n, options, critic, choice) |
| 2 Ideate · design | Designer | aidlc-design-brief | inception/ | design/design-brief.md |
| 2 Ideate · design | Designer; a person chooses | aidlc-visual-direction (only with no design system) | brief, stories | design/visual-direction.md (VD-x), design/directions/ (tokens, specimens); the choice becomes design-hub/ |
| 2 Ideate · design | Designer + PO | aidlc-prototype (when real users must try it) | brief, stories, the project's design tokens | design/prototypes/P-nn-*/ (variants, F-n findings, PO decision) |
| 2 Ideate · design | Designer | design-hub-tokens | design system docs | design-hub/ token files (JSON and CSS), rules.md |
| 2 Ideate · design | Designer | aidlc-screen-specs | brief, stories | design/flows.md, design/screens/ |
| 2 Ideate · design | Designer | aidlc-html-design (uses design-hub-html-builder) | specs, tokens | design/html/ |
| 2 Ideate · design | Designer | design-hub-review | html, design-hub rules | review report |
| 2 Ideate · design | Designer (+ design critic sub-agent) | aidlc-design-critique | the rendered screens, flows, design rules | design/critique.md (DC-n, decisions), design/critique/ (pictures); qa/design-critique.md in Launch |
| 2 Ideate · design | Designer | aidlc-design-traceability | stories, specs, html | design/traceability.md (Result: PASS/FAIL) |
| 2 Ideate · design | Designer | design-hub-figma-sync (optional) | tokens, html | Figma file, design/figma-map.json |
| 2 Ideate · architecture | Architect | aidlc-architecture-design | inception, design | construction/architecture.md |
| 2 Ideate · architecture | Architect | aidlc-technical-breakdown (only for work too complex to slice) | design note, architecture, the code, git history | construction/breakdown.md (CMP-n, SEAM-n, the cuts not made) |
| 2 Ideate · architecture; Spike lane | Architect or Developer | aidlc-spike (when nobody knows) | the unknowns of breakdown.md, D-n, A-n, NFRs | construction/spikes.md (SPK-n, pass mark, evidence, answer) |
| 2 Ideate · architecture | Architect + Developer | aidlc-build-sequence (after a breakdown) | breakdown.md, spikes.md | the Steps of construction/breakdown.md (STEP-n) |
| 2 Ideate · architecture | Architect | aidlc-adr-records | design-note.md choices | system/adr/ (global) |
| 2 Ideate · architecture | Architect | aidlc-diagrams | the code, knowledge hub, design note, contracts | construction/diagrams.md |
| 2 Ideate · architecture | Architect | aidlc-domain-api-design (+ the project's contract check, if any) | stories, design note, screens, the project's route and error definitions | construction/<unit>/ domain-model, api, openapi (project safety fields) |
| 2 Ideate · architecture | Architect | aidlc-threat-model (when the feature adds attack surface) | architecture, contracts, security NFRs | construction/threat-model.md (TM-nnn) |
| 2 Ideate · test | QA | aidlc-test-strategy | requirements, architecture | qa/test-plan.md |
| 2 Ideate · test | QA | aidlc-test-case-design | stories, plan, contracts, screens | qa/test-cases.md, test-cases.csv |
| 2 Ideate · spec | Architect | aidlc-agent-spec | all of the above, the code | construction/<unit>/spec.md |
| 2 Ideate · plan | Architect + Developer | aidlc-task-breakdown | all of the above | construction/tasks.md, tasks.csv |
| — | — | **Gate G2 Spec Freeze** | | gates.md |
| 3 Develop · slice | Developer + Architect | aidlc-ticket-contract | spec, contract, tasks.md, risk tiers | construction/tickets/T-nnn.md (criteria with levels, data, tier, flag, rollback) |
| 3 Develop · plan | Developer (a person approves) | aidlc-task-plan | ticket, repo, ADRs | construction/plans/T-nnn.md, approved before code |
| 3 Develop | Developer | aidlc-tdd-acceptance | acceptance criteria, plan's test surface | tests tagged US-xxx.n; evidence/T-nnn-red.json, -green.json |
| 3 Develop · build | Developer (+ coder sub-agent in a worktree) | aidlc-agent-run | approved plan | commits with Task and model trailers, under the size cap |
| 3 Develop | Developer | aidlc-task-implementation | task, contracts, screens | code, task status |
| 3 Develop | Developer | aidlc-ui-quality (when a screen changes) | the changed UI code, the running app | the `## UI` part of the review report |
| 3 Develop | Developer (+ reviewer sub-agent) | aidlc-code-review | diff, spec | review report (the AI pre-review); input to G3 |
| 3 Develop · review | Developer + a human reviewer | aidlc-tier-review | diff, risk tiers, checklist | construction/reviews/T-nnn.md; input to G3 |
| 3 Develop · Tier 3 | Developer | aidlc-mutation-gate | critical modules the change touches | evidence/T-nnn-mutation.json (score, survivors) |
| 3 Develop | Developer | aidlc-delivery-report | task, evidence | PR text, task status, bolt report |
| 4 Launch · collect | Operations + Developer | aidlc-release-candidate | commits base..RC, tickets, gates, reviews | operations/release/manifest.md, flags.md; entry criteria |
| 4 Launch · assure | QA (+ release critic sub-agent) | aidlc-release-assurance | the checked-out RC, evidence, specs | assurance.json, mutation.json, critic.md, gaps.md (RG-n → test → DEF or kept); input to G4 |
| 4 Launch | QA | aidlc-test-execution | test cases, running build, CI results | qa/results.csv, qa/defects/ |
| 4 Launch | Designer | aidlc-design-traceability (verify mode) | screens, running product | qa/design-review.md |
| 4 Launch | QA | aidlc-release-readiness | plan, results, defects | qa/release-readiness.md; input to G4 |
| 4 Launch | Operations | aidlc-observability-slo | NFRs, architecture | operations/observability.md |
| 4 Launch | Operations | aidlc-incident-response (runbooks) | alerts, failure modes | operations/runbooks/, incident-process.md |
| 4 Launch | Operations | aidlc-deployment-plan | architecture, QA gate | operations/deployment-plan.md, release-checklist.md, rollback-rehearsal.json; input to G5 |
| 4 Launch · pipeline | Operations + Developer | aidlc-pipeline-change | workflows, Dockerfile, compose.yaml | the change, pipeline-review.md (read by a person); input to G5 |
| 4 Launch · data | Architect + Developer | aidlc-state-migration | plans' Migrations, code that reads or writes local state | migrations.md (MIG-n); input to G5 |
| 4 Launch · validate | QA + Operations | aidlc-release-validation | an instance the owner started | validation-<ring>.json, validation.md |
| 4 Launch, 5 Curate | Operations + PO | aidlc-delivery-metrics | git history, evidence, defects | deployment frequency, change failure rate, mutation score, cycle time, bug escape rate, defect fix time, agent share; aidlc/curate/dashboard.md |
| Any (small change) | Developer + one approver | aidlc-fast-lane | the intent, the code it touches, risk-tiers.md | change.md, evidence, review record; G1+G2 in one approval, then G3 |
| Any (after install) | Operations + owner | aidlc-adopt | the installed framework, the project's README, build file and CI | retargeted wording, tiers and commands; docs/aidlc/adoption.md |
| 5 Curate | Operations | aidlc-log-analysis | the owner's instance logs (JSON lines) | anomalies against aidlc/curate/baseline.json, route templates and codes only |
| 5 Curate | Operations (+ triage agent) | aidlc-incident-response (incidents) | logs, recent commits, flags, timeline | aidlc/curate/triage/, operations/postmortems/ with AI involvement and typed actions, proposed tasks |
| 5 Curate | Operations + Developer | aidlc-learn-loop | defects (class), post-incident reviews | learned rules LR-n with eval fixtures, skills with evals, recurrence per class |
| 5 Curate | Operations + owner | aidlc-instruction-review | .claude/CLAUDE.md, rule files | stale names, drifted copies, docs/aidlc/instruction-reviews.md |
| 5 Curate | Operations + Developer | aidlc-living-docs | README, docs/, runbook, the code | doc drift findings, updated docs checked by a person |
| 5 Curate | Operations + PO + Architect | aidlc-tech-debt | coverage, git churn, markers, mutation runs, flags, ADRs | DEBT-n ranked by tier; picks into docs/aidlc/improvement-backlog.md |
| 5 Curate | Operations + PO | aidlc-retrospective | gate log, change requests, defects, metrics | operations/retro.md (RA-n actions) |
| 5 Curate | Operations + PO | aidlc-ops-feedback-loop | production feedback | operations/feedback/, next intent |
| After G2 | Product Owner | aidlc-change-request | the frozen spec, the IDs that change | inception/change-requests.md (CR-nnn), impact list |
| All (first on an existing codebase) | Architect + every role | aidlc-repo-knowledge | the repository (any stack), database snapshots (dump, SQLite, read-only live catalog) | generated/ technical pages via the `generic` profile, sources/db/*.json |
| All (mainly 1 Analyze, 5 Curate) | Product Owner + Designer | aidlc-business-knowledge | business evidence mined from code, tests and schema, README and docs | product/ pages with BR-nn, evidence and confidence; questions for the PO |
| All | Every role | aidlc-knowledge-hub | aidlc/knowledge/, the code | answers with sources; generated/ fact pages, INDEX.md |
| All | Orchestrator | aidlc-workflow-status | aidlc/specs/ | status, next step, gate rows on approval |
| All | Operations | aidlc-audit | session transcripts, aidlc/specs/, aidlc/config.toml [audit] | aidlc/audit/ runs.csv, sessions.csv, report, reviews/AR-*.md |

**Slash commands** (`.claude/commands/`): one cycle, typed by a person. Each one routes to the skills
above as the owning role and stops at every gate.

| Command | Runs |
|---|---|
| `/aidlc [NNN]` | Status, read-only: phase, gaps, next gate, next command |
| `/aidlc-next <NNN> [go]` | The next step from the status scan, one skill, then stops (type it again to keep the cycle going) |
| `/aidlc-run <NNN> [small] [ui\|no-ui]` | Every step to the next gate (G1 or G2), stopping only for a round of questions or decisions |
| `/aidlc-fast <what you want \| NNN>` | Fast lane: one page, one approval, then tests, code and pre-review to G3 |
| `/aidlc-product <idea> [research\|prd\|epics\|roadmap]` | Before a feature: market-research → product-requirements → epic-breakdown → roadmap-priorities |
| `/aidlc-market <idea>` | Product level: market-research, findings with sources, go or no-go |
| `/aidlc-prd <idea or initiative>` | Product level: product-requirements, the PRD |
| `/aidlc-epics <initiative or request>` | Product level: epic-breakdown, epics and user stories |
| `/aidlc-roadmap` | Product level: roadmap-priorities, epics and backlog items ranked |
| `/aidlc-planning [round] [<initiative> \| step]` | Product level: planning-round, several initiatives through five steps with deadlines |
| `/aidlc-assess <initiative>` | Product level: technical-assessment, feasibility, options, dependencies, rough estimate |
| `/aidlc-align <initiative>` | Product level: business-alignment, MVP, rules and quarterly deliverables with the business owner |
| `/aidlc-capacity [round]` | Product level: capacity-check, effort against each team's time, proposed roadmap |
| `/aidlc-planning-review [round]` | Product level: planning-round, a readiness verdict for each initiative |
| `/aidlc-new <intent>` | Lane, new `NNN-slug/` folder, then Phase 1 |
| `/aidlc-analyze <NNN> [extract\|synthesize\|requirements\|risks\|gaps\|validate\|stories\|brief]` | Phase 1, step by step: requirements-extraction → research-synthesis → requirements-analysis → risk-identification → gap-analysis with question-sweep → stakeholder-validation → stories → requirements-brief → G1 |
| `/aidlc-extract <NNN> <material>` | Phase 1: requirements-extraction (classify each source, quote every statement) |
| `/aidlc-synthesize <NNN>` | Phase 1: research-synthesis across the sources |
| `/aidlc-questions <NNN> [for <stakeholder>]` | Phase 1: question-sweep (perspectives + fresh-context analyst) |
| `/aidlc-risks <NNN> [top N]` | Phase 1: risk-identification (risks, dependencies, blockers, ranked) |
| `/aidlc-gaps <NNN>` | Phase 1: gap-analysis (lint, lenses, questions before design, assumptions, ambiguity) |
| `/aidlc-validate <NNN> [stakeholder]` | Phase 1: stakeholder-validation (human review, read-backs, conflicts decided) |
| `/aidlc-brief <NNN>` | Phase 1: requirements-brief, signed by the PO at G1 |
| `/aidlc-ideate <NNN> [decisions\|design\|architecture\|test\|spec\|plan\|check]` | Phase 2: decisions first, then the tracks, unit specs, task-breakdown |
| `/aidlc-decisions <NNN>` | Phase 2: design-decisions step 1, the D-n list |
| `/aidlc-options <NNN> [D-n]` | Phase 2: options per decision, then the critic argues against the favourite |
| `/aidlc-adr <NNN> <D-n> <choice>` | Phase 2: record the person's choice, adr-records |
| `/aidlc-diagram <NNN\|system> <kind> [subject]` | Phase 2: diagrams (context, container, sequence, dataflow, state, er) |
| `/aidlc-breakdown <NNN> [split\|spikes\|sequence\|tasks\|check]` | Phase 2: technical-breakdown → spike → build-sequence → task-breakdown, for a complex technical change |
| `/aidlc-spike <NNN> <question \| SPK-n>` | Phase 2 or the Spike lane: one question, one time-boxed experiment |
| `/aidlc-direction <NNN> [the look so far]` | Phase 2: visual-direction, two or three looks on a real screen; a person chooses |
| `/aidlc-prototype <NNN> <question>` | Phase 2: prototype variants; then findings and the PO's decision |
| `/aidlc-critique <NNN> [SCR-nnn]` | Phase 2 (and 4, on the build): design-critique, the critic in screens mode; the Designer decides on each DC-n |
| `/aidlc-contract <NNN> [UOW-n]` | Phase 2: domain-api-design + the project's contract check, if any |
| `/aidlc-spec <NNN> <UOW-n>` | Phase 2: agent-spec |
| `/aidlc-ideate-check <NNN>` | Phase 2: every Ideate checker + the critic in validate mode, before G2 |
| `/aidlc-develop <NNN> [T-nnn]` | Phase 3, one ticket: plan (approved) → tests first → build → review at the tier → G3 → delivery report |
| `/aidlc-tickets <NNN> [UOW-n]` | Phase 3: ticket-contract, slice the spec into tickets |
| `/aidlc-plan <NNN> <T-nnn>` | Phase 3: task-plan; stops for a person's approval |
| `/aidlc-tests <NNN> <T-nnn>` | Phase 3: tdd-acceptance at each criterion's level; red run recorded |
| `/aidlc-build <NNN> <T-nnn> [--unattended]` | Phase 3: agent-run, attended or coder sub-agent in a worktree; batch check |
| `/aidlc-review <NNN> <T-nnn>` | Phase 3: tier-review with the code-review pre-review; mutation on Tier 3 |
| `/aidlc-ui-review [<NNN> <T-nnn>\|<files>]` | Phase 3: ui-quality on the changed screens |
| `/aidlc-mutate <NNN> <T-nnn>` | Phase 3: mutation-gate on the critical modules touched |
| `/aidlc-refactor <target> [goal]` | Phase 3: behaviour-preserving refactor, green before and after |
| `/aidlc-debug <error>` | Phase 3: root cause from the error and code flow, a failing test, then `/aidlc-fix` |
| `/aidlc-explain <target>` | Any phase: explain code or an algorithm, read-only |
| `/aidlc-develop-check <NNN> <T-nnn>` | Phase 3: entry and exit criteria, every Develop checker, then the G3 pack |
| `/aidlc-launch <NNN> [test\|ops]` | Phase 4: RC, assurance, test execution, release readiness (G4); pipeline, data steps, release plan, rehearsed rollback, preview ring (G5); main ring, launch check |
| `/aidlc-rc <NNN>` | Phase 4: release-candidate, manifest and entry criteria |
| `/aidlc-assure <NNN>` | Phase 4: release-assurance, full suite, mutation re-check, critic, gaps |
| `/aidlc-pipeline <kind> <change>` | Phase 4: pipeline-change, read by a person |
| `/aidlc-migration <NNN>` | Phase 4: state-migration, expand → contract |
| `/aidlc-release-plan <NNN>` | Phase 4: deployment-plan with rings, signals, rollback |
| `/aidlc-rollback <NNN> [rehearse\|runbook]` | Phase 4: rehearse the revert in a worktree; rollback runbook |
| `/aidlc-rollout <NNN> [ring]` | Phase 4: ring by ring, the owner runs each |
| `/aidlc-smoke <port> [NNN ring]` | Phase 4: release-validation, read-only smoke and health checks |
| `/aidlc-flags [NNN]` | Phase 4/5: rollout flags, stale flags, removal tickets |
| `/aidlc-metrics [weeks]` | Phase 4/5: delivery-metrics |
| `/aidlc-launch-check <NNN>` | Phase 4: entry and exit criteria, then the G4 and G5 packs |
| `/aidlc-curate [NNN] [signals\|incident\|learn\|upkeep\|review]` | Phase 5, ending with backlog items and the next intent |
| `/aidlc-adopt [scan]` | After installing the framework: retarget it to this project |
| `/aidlc-logs <file>` | Phase 5: log-analysis against the baseline |
| `/aidlc-triage <file> <time> "<symptom>"` | Phase 5: read-only triage by the triage agent; the owner mitigates |
| `/aidlc-rca <triage\|PM>` | Phase 5: root cause traced; the owner accepts or rejects |
| `/aidlc-pir <PM\|NNN>` | Phase 5: post-incident review with the AI checklist, `pir_check.py` |
| `/aidlc-learn <DEF\|PM\|metrics>` | Phase 5: learned rule LR-n with fixtures; recurrence |
| `/aidlc-skillify <task>` | Phase 5: a repeated task becomes a skill with evals |
| `/aidlc-instructions [check\|review]` | Phase 5: instruction file review |
| `/aidlc-docs [--base ref]` | Phase 5: living docs, drift against the code |
| `/aidlc-debt` | Phase 5: technical debt ranked by tier |
| `/aidlc-perf <file>` | Phase 5: performance suggestions from per-route p95 |
| `/aidlc-dashboard [--log file]` | Phase 5: every Curate signal on one page |
| `/aidlc-curate-check` | Phase 5: exit criteria (`curate_dashboard.py --check`) |
| `/aidlc-gate <G> <NNN> [scope]` | Gate pack; writes `gates.md` only on a named person's decision |
| `/aidlc-cr <NNN> <change>` | Change request after G2 |
| `/aidlc-fix <DEF-nnnn>` | Bug-fix lane: failing test → fix → G3 |
| `/aidlc-audit [report\|review] [NNN]` | The framework's own cost, tokens and findings; the framework review |

**Orchestrator scripts** (`aidlc-workflow-status/scripts/`):

| Script | Answers |
|---|---|
| `aidlc_status.py` | Where is each feature, and what is next? |
| `aidlc_gate.py G1..G5 --root NNN` | Is this gate ready to present? One evidence table |
| `aidlc_trace.py --root NNN` | Is every criterion and NFR covered end to end? `--id` gives the impact of one ID |
| `aidlc_metrics.py` | How did the cycles go, in numbers? |
| `aidlc_doctor.py` | Are the framework files and the specs consistent? `--sync-mirror` updates the copies |
| `aidlc_config.py` | What does the project configuration say? Also `next` (free feature, ADR and port numbers across worktrees and branches), `new-feature`, `init` |
| `lane_check.py --base main` | Which commits with product code are in no lane? `--merged`: which are already on the default branch? |

**Human gates** (who approves): G1 Requirements Signoff (PO), G2 Spec Freeze (Architect, PO, QA lead,
Design lead if UI), G3 Code Review (a developer other than the author), G4 Release Readiness (PO + QA lead),
G5 Deployment Approval (release approver).
