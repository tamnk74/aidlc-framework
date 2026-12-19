# AI-DLC in Kestrel

Kestrel is built with the **spec-driven AI-DLC framework** (ADR-0009): the AI-DLC Reference Guide's
five phases, five pillars and human checkpoints, with one addition, spec-driven development. The
spec (requirements, acceptance criteria, contracts, screens, test cases) is written, checked and
frozen before code, and code is checked against the spec.

- The rulebook: [`.claude/skills/aidlc-workflow-status/references/framework.md`](../../.claude/skills/aidlc-workflow-status/references/framework.md)
  (phases, gates, artifact layout, IDs, roles, rules R1-R12, pillars, lanes).
- Every command: [COMMANDS.md](COMMANDS.md). Try it end to end: [TESTING.md](TESTING.md).
- Kestrel's rules every session loads: [`.claude/CLAUDE.md`](../../.claude/CLAUDE.md).
- The runbook, step by step for every phase, gate and lane: [`runbook/`](../../runbook/README.md), a local
  Astro Starlight site (`pnpm runbook`, then http://127.0.0.1:4321).

Nothing needs installing beyond the repo's own tools and Python 3.11+: the framework is skills,
role personas and slash commands in `.claude/`, plus checker scripts in plain Python.

## The five phases in Kestrel

| Phase | What happens | Skills (in order) | Exit gate | Kestrel reading |
|---|---|---|---|---|
| 1 Analyze | intent → requirements, stories with Given/When/Then criteria, units of work | `aidlc-requirements-analysis` | G1 Requirements signoff | Requirements name the safety rule a change touches |
| 2 Ideate | screens, architecture, ADRs, contracts, threat model, test plan and cases, tasks | design track (UI only), architecture track, test track, then `aidlc-task-breakdown` | G2 Spec freeze | Threat model for every new route, WebSocket, write or way to a secret; design tokens are `src/web/tokens.css` |
| 3 Develop | one task at a time, test first, reviewed against the spec | `aidlc-task-implementation` → `aidlc-tdd-acceptance` → `aidlc-code-review` → G3 → `aidlc-delivery-report` | G3 Code review, per change | `/kestrel-verify` produces the evidence; Tier 3 files read line by line |
| 4 Launch | test execution, release readiness; release checklist and rollback | `aidlc-test-execution` → `aidlc-release-readiness` → G4; `aidlc-deployment-plan` → G5 | G4, G5 | No environment to deploy: G5 is the owner asking for the merge; observability only for long-running operations |
| 5 Curate | incidents and postmortems, retrospective, feedback → next intent | `aidlc-incident-response`, `aidlc-retrospective`, `aidlc-ops-feedback-loop`, `aidlc-audit` | next cycle's G1 | A safety incident (unintended write, leaked secret) always gets a postmortem |

Lanes keep small work small: **small change** (one story), **bug fix**, **spike**, **change request**
(after G2), **security fix**. Skipping a phase is fine; skipping a gate is not.

## Where things live

| What | Where |
|---|---|
| One feature's whole spec and its gate log | `aidlc/specs/NNN-slug/` (`gates.md`, `inception/`, `design/`, `construction/`, `qa/`, `operations/`) |
| Decisions | `aidlc/specs/system/adr/` (global numbering; 0001-0007 are the pre-framework SDD decisions) |
| Product terms, data classification | `aidlc/specs/system/glossary.md` |
| How the system works today, per role | `aidlc/knowledge/` (curated pages + `generated/` from the code) |
| Project configuration | `aidlc/config.toml` |
| Safety contract, conventions | `.claude/CLAUDE.md` |
| Which files enforce the safety contract | [risk-tiers.md](risk-tiers.md) + `.github/CODEOWNERS` |
| Pre-framework architecture changes | [architecture-review-log.md](architecture-review-log.md) (closed; new ones are ADRs) |
| Standing improvement backlog | [improvement-backlog.md](improvement-backlog.md) |

## Human gates

| Gate | Guide checkpoint | Approver in Kestrel | Evidence |
|---|---|---|---|
| G1 Requirements signoff | Requirements Signoff | Product Owner (the repo owner) | `aidlc_gate.py G1` |
| G2 Spec freeze | Architecture Approval | Architect, Product Owner, QA lead (+ Design lead for UI) | `aidlc_gate.py G2`: contracts, test cases, tasks, threats, design trace |
| G3 Code review | Code Review | a person who did not write the change | `/kestrel-verify` + `aidlc_gate.py G3`, the PR checklist, CODEOWNERS on Tier 3 |
| G4 Release readiness | (test report) | Product Owner, QA lead | `aidlc_gate.py G4`, `release-readiness.md` |
| G5 Deployment approval | Deployment Approval | release approver: the owner asks for the merge | `aidlc_gate.py G5`, release checklist, rollback |

Each decision is one row in the feature's `gates.md`, written only when the named person said so (R4).

## The five pillars

| Pillar | In this repo |
|---|---|
| Governance | gates G1-G5 and the gate log; rules R1-R12; one owner per artifact; change requests after freeze; the safety contract (`.claude/CLAUDE.md`); risk tiers with CODEOWNERS on every Tier 3 file |
| Context | `aidlc/specs/` (requirements, glossary, ADRs, contracts); the knowledge hub `aidlc/knowledge/` with facts generated from the code; `.claude/CLAUDE.md` |
| Evaluation | test cases from criteria before code; tests tagged with criterion IDs (`ac_test_coverage.py`); unit tests with coverage floors (74/74/67/62%, Tier 3 guard held higher); integration on k3s; e2e scenarios; independent QA sub-agent; CodeQL; dependency advisories; gitleaks; Trivy |
| Automation | checker scripts per skill; `aidlc_gate.py` per gate; `pnpm repo:check` and the framework's tests in CI; `./init.sh`; `release.yml` on `v*` tags; Dependabot |
| Observability | `aidlc_metrics.py` (time between gates, change requests, traceability, pass rates, defects); `/aidlc-audit` (AI cost and rework per skill and feature); the CI coverage summary |

## Security controls by phase

| Phase | Controls |
|---|---|
| Analyze | data classification (`system/glossary.md`); each requirement that adds a change names its safety rule |
| Ideate | STRIDE per component; threat model (`TM-nnn`, each mitigation proven by a test case) for new attack surface; session token and guards in every design |
| Develop | `diff_guard.py` (secrets, debug leftovers); CodeQL, dependency advisories, gitleaks; PR security checklist; Tier 3 line review |
| Launch | security test cases for each mitigated threat and for `--read-only` / production / typed name; Trivy image scan; no High threat open at G5 |
| Curate | postmortems for safety incidents; vulnerability fixes as tasks with a threat row and a regression case; Dependabot |

## Metrics

`python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_metrics.py` prints the lifecycle numbers
for every feature from its files: time between gates, gates with conditions, change requests,
traceability completeness, criterion coverage by tests, test pass rate, open defects and threats.
`/aidlc-audit` adds the AI cost per skill, phase and feature. Uptime, MTTD and MTTR do not apply:
Kestrel runs on the user's own machine; postmortems record detection and restore times instead.

## Commands

The most used ones; [COMMANDS.md](COMMANDS.md) lists every command.

| Command | What it does |
|---|---|
| `./init.sh` | install, `pnpm repo:check`, lint, typecheck, unit tests with coverage |
| `pnpm repo:check [--scans]` | Tier 3 owners, coverage floors, AI-DLC config, framework, specs, knowledge hub; `--scans` adds gitleaks and dependency advisories |
| `/aidlc [NNN]` | where each feature stands and the next step |
| `/aidlc-new <intent>` | start new work (picks the lane) |
| `/aidlc-next NNN` | run the next step of a feature |
| `/aidlc-gate <G> NNN` | a gate's evidence pack |
| `/kestrel-verify` | the Definition of Done on the branch, ending in Ready / Not ready |
