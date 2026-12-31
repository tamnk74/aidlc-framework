# AI-DLC

This project is built with the **spec-driven AI-DLC framework**: the AI-DLC Reference Guide's
five phases, five pillars and human checkpoints, with one addition, spec-driven development. The
spec (requirements, acceptance criteria, contracts, screens, test cases) is written, checked and
frozen before code, and code is checked against the spec.

- The rulebook: [`.claude/skills/aidlc-workflow-status/references/framework.md`](../../.claude/skills/aidlc-workflow-status/references/framework.md)
  (phases, gates, artifact layout, IDs, roles, rules R1-R12, pillars, lanes).
- Why it works this way: [`theory.md`](../../.claude/skills/aidlc-workflow-status/references/theory.md). Who may do what, and with which data:
  [`policy.md`](../../.claude/skills/aidlc-workflow-status/references/policy.md), with this project's own decisions in `docs/aidlc/policy.md`.
  Each rule explained: [`rules.md`](../../.claude/skills/aidlc-workflow-status/references/rules.md).
- Every command: [COMMANDS.md](COMMANDS.md).
- The project's rules every session loads: [`.claude/CLAUDE.md`](../../.claude/CLAUDE.md).

Nothing needs installing beyond the project's own tools and Python 3.11+: the framework is skills,
role personas and slash commands in `.claude/`, plus checker scripts in plain Python.

## The five phases

| Phase | What happens | Skills (in order) | Exit gate | Project reading |
|---|---|---|---|---|
| 1 Analyze | intent → requirements, stories with Given/When/Then criteria, units of work | `aidlc-requirements-analysis` | G1 Requirements signoff | Requirements name the safety rule (from the project's CLAUDE.md) a change touches |
| 2 Ideate | screens, architecture, ADRs, contracts, threat model, test plan and cases, tasks | design track (UI only), architecture track, test track, then `aidlc-task-breakdown` | G2 Spec freeze | Threat model for every new endpoint, write or way to a secret; the design system is the project's own tokens |
| 3 Develop | one task at a time, test first, reviewed against the spec | `aidlc-task-implementation` → `aidlc-tdd-acceptance` → `aidlc-code-review` → G3 → `aidlc-delivery-report` | G3 Code review, per change | The project's checks (`[commands]` in `aidlc/config.toml`) produce the evidence; Tier 3 files read line by line |
| 4 Launch | test execution, release readiness; release checklist and rollback | `aidlc-test-execution` → `aidlc-release-readiness` → G4; `aidlc-deployment-plan` → G5 | G4, G5 | In a one-person project with no environment to deploy, G5 can be the owner asking for the merge |
| 5 Curate | incidents and postmortems, retrospective, feedback → next intent | `aidlc-incident-response`, `aidlc-retrospective`, `aidlc-ops-feedback-loop`, `aidlc-audit` | next cycle's G1 | A safety incident (unintended write, leaked secret) always gets a postmortem |

Lanes keep small work small: **small change** (one page, `/aidlc-fast`), **bug fix**, **spike**, **change request**
(after G2), **security fix**. Skipping a phase is fine; skipping a gate is not.

## Where things live

| What | Where |
|---|---|
| One feature's whole spec and its gate log | `aidlc/specs/NNN-slug/` (`gates.md`, `inception/`, `design/`, `construction/`, `qa/`, `operations/`) |
| Market research, PRD, epics, roadmap and planning rounds, above the features | `aidlc/product/` |
| Decisions | `aidlc/specs/system/adr/` (global numbering) |
| Product terms, data classification | `aidlc/specs/system/glossary.md` |
| How the system works today, per role | `aidlc/knowledge/` (curated pages + `generated/` from the code) |
| Project configuration | `aidlc/config.toml` |
| Safety rules, conventions | `.claude/CLAUDE.md` |
| Which files enforce the safety contract | [risk-tiers.md](risk-tiers.md) + `.github/CODEOWNERS` |
| Standing improvement backlog | [improvement-backlog.md](improvement-backlog.md) |

## Human gates

| Gate | Guide checkpoint | Approver | Evidence |
|---|---|---|---|
| G1 Requirements signoff | Requirements Signoff | Product Owner | `aidlc_gate.py G1` |
| G2 Spec freeze | Architecture Approval | Architect, Product Owner, QA lead (+ Design lead for UI) | `aidlc_gate.py G2`: contracts, test cases, tasks, threats, design trace |
| G3 Code review | Code Review | a person who did not write the change | the project's checks + `aidlc_gate.py G3`, the PR checklist, CODEOWNERS on Tier 3 |
| G4 Release readiness | (test report) | Product Owner, QA lead | `aidlc_gate.py G4`, `release-readiness.md` |
| G5 Deployment approval | Deployment Approval | release approver | `aidlc_gate.py G5`, release checklist, rollback |

Each decision is one row in the feature's `gates.md`, written only when the named person said so (R4).

## The five pillars

| Pillar | In this repo |
|---|---|
| Governance | gates G1-G5 and the gate log; rules R1-R12; one owner per artifact; change requests after freeze; the project's safety rules (`.claude/CLAUDE.md`); risk tiers with CODEOWNERS on every Tier 3 file |
| Context | `aidlc/specs/` (requirements, glossary, ADRs, contracts); the knowledge hub `aidlc/knowledge/` with facts generated from the code; `.claude/CLAUDE.md` |
| Evaluation | test cases from criteria before code; tests tagged with criterion IDs (`ac_test_coverage.py`); unit tests with coverage floors that only go up; integration and e2e scenarios; independent QA sub-agent; static analysis, dependency advisories and secret scanning in CI |
| Automation | checker scripts per skill; `aidlc_gate.py` per gate; the project's check command and the framework's tests in CI |
| Observability | `aidlc_metrics.py` (time between gates, change requests, traceability, pass rates, defects); `/aidlc-audit` (AI cost and rework per skill and feature); the CI coverage summary |

## Security controls by phase

| Phase | Controls |
|---|---|
| Analyze | data classification (`system/glossary.md`); each requirement that adds a change names its safety rule |
| Ideate | STRIDE per component; threat model (`TM-nnn`, each mitigation proven by a test case) for new attack surface; authentication and authorization in every design |
| Develop | `diff_guard.py` (secrets, debug leftovers); static analysis, dependency advisories, secret scanning; PR security checklist; Tier 3 line review |
| Launch | security test cases for each mitigated threat and for the project's safety rules; container or dependency scan; no High threat open at G5 |
| Curate | postmortems for safety incidents; vulnerability fixes as tasks with a threat row and a regression case; dependency alerts triaged |

## Metrics

`python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_metrics.py` prints the lifecycle numbers
for every feature from its files: time between gates, gates with conditions, change requests,
traceability completeness, criterion coverage by tests, test pass rate, open defects and threats.
`/aidlc-audit` adds the AI cost per skill, phase and feature. Where there is no hosted service, uptime, MTTD and MTTR do not apply;
postmortems record detection and restore times instead.

## Commands

The most used ones; [COMMANDS.md](COMMANDS.md) lists every command.

| Command | What it does |
|---|---|
| `/aidlc [NNN]` | where each feature stands and the next step |
| `/aidlc-product <idea>` | a new product or a big initiative: market research, PRD, epics and user stories, roadmap |
| `/aidlc-planning <round>` | several initiatives to plan by a date: PRD, technical assessment, business alignment, capacity, readiness |
| `/aidlc-new <intent>` | start new work (picks the lane) |
| `/aidlc-run NNN` | run every step to the next gate, with one round of questions at a time |
| `/aidlc-next NNN` | run the next step of a feature |
| `/aidlc-gate <G> NNN` | a gate's evidence pack |
