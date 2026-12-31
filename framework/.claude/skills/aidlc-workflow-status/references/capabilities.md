# Capability matrix: which skills cover what, in which phase

The [maturity model](maturity.md) says how far a team has got. This page says in which areas: twelve capability domains against the five
phases, with the skill that covers each cell and the parts that stay yours.

**A capability does not belong to a phase.** Use it where it is worth something: in any order, again and again, and only as much as
the change needs (the lanes, [rulebook](framework.md) section 9). A skill shown in one phase can be asked for in another. The gates
are the exception: G1 to G5 stay where they are.

In each cell, a name in code style is an installed skill. **Yours** marks work the framework does not do: bring your own tool or
practice, or leave it out and say why.

## The matrix

| Domain | Analyze | Ideate | Develop | Launch | Curate |
|---|---|---|---|---|---|
| **Strategy & value** | `aidlc-market-research`, `aidlc-product-requirements`, `aidlc-epic-breakdown`, `aidlc-business-alignment`, `aidlc-planning-round` | `aidlc-design-decisions` | `aidlc-roadmap-priorities`, `aidlc-task-breakdown` | **Yours:** go-to-market, proof of value | `aidlc-ops-feedback-loop`, `aidlc-roadmap-priorities` |
| **Requirements & insights** | `aidlc-requirements-extraction`, `aidlc-research-synthesis`, `aidlc-requirements-analysis`, `aidlc-gap-analysis` | `aidlc-screen-specs` | `aidlc-ticket-contract`, `aidlc-change-request` | `aidlc-release-readiness` | `aidlc-ops-feedback-loop` |
| **Architecture & design** | `aidlc-repo-knowledge` | `aidlc-architecture-design`, `aidlc-domain-api-design`, `aidlc-prototype`, `aidlc-html-design` | `aidlc-change-request`, when a contract must change | `aidlc-deployment-plan` | `aidlc-tech-debt` |
| **Engineering & implementation** | `aidlc-spike` for a question no document answers | `aidlc-technical-breakdown`, `aidlc-build-sequence`, `aidlc-agent-spec` | `aidlc-task-implementation`, `aidlc-code-review` | `aidlc-release-candidate`, `aidlc-pipeline-change` | `aidlc-tech-debt` |
| **Data & AI** | `aidlc-requirements-analysis` records data classes. **Yours:** is AI feasible here | `aidlc-domain-api-design` for data models. **Yours:** data pipelines, model design | **Yours:** data engineering, model training | `aidlc-state-migration`. **Yours:** model validation, data quality gates | `aidlc-log-analysis`. **Yours:** drift detection, retraining |
| **Quality & testing** | `aidlc-risk-identification` | `aidlc-test-strategy`, `aidlc-test-case-design` | `aidlc-tdd-acceptance`, `aidlc-mutation-gate`. **Yours:** static analysis | `aidlc-release-assurance`, `aidlc-test-execution`. **Yours:** acceptance sessions, load tools | `aidlc-learn-loop`. **Yours:** chaos experiments |
| **Security & compliance** | `aidlc-risk-identification` | `aidlc-threat-model` | `aidlc-code-review`, secret scan included. **Yours:** SAST, DAST, dependency scanner | `aidlc-release-assurance` runs your scans. **Yours:** penetration testing | `aidlc-incident-response`. **Yours:** vulnerability monitoring |
| **Delivery & operations** | `aidlc-requirements-analysis` for service targets, `aidlc-capacity-check` for team capacity. **Yours:** infrastructure capacity | `aidlc-architecture-design` for the deployment view | `aidlc-pipeline-change`. **Yours:** environments, infrastructure as code | `aidlc-deployment-plan`, `aidlc-release-validation`. **Yours:** the deployment itself (R9) | `aidlc-incident-response`, `aidlc-delivery-metrics`. **Yours:** on-call, cloud cost |
| **Observability & insights** | `aidlc-requirements-analysis` for success measures | `aidlc-observability-slo`, planned early | `aidlc-ticket-contract` for flags. **Yours:** telemetry libraries | `aidlc-observability-slo`, `aidlc-incident-response` | `aidlc-log-analysis`. **Yours:** AIOps, dashboard tooling |
| **Collaboration & knowledge** | `aidlc-stakeholder-validation`, `aidlc-knowledge-hub` | `aidlc-adr-records`, `aidlc-diagrams` | `aidlc-delivery-report` | `aidlc-incident-response` for runbooks. **Yours:** user guides, training | `aidlc-living-docs`, `aidlc-retrospective` |
| **Governance & risk** | `aidlc-requirements-brief` (G1), the [policy](policy.md) | `aidlc-design-decisions`, `aidlc-adr-records` (G2) | `aidlc-tier-review` (G3), the guard | `aidlc-release-readiness` (G4), G5 | `aidlc-audit`, `aidlc-instruction-review` |
| **Automation & AI enablement** | `aidlc-adopt` | `aidlc-agent-spec` | `aidlc-agent-run` | `aidlc-pipeline-change`. **Yours:** release automation | `aidlc-learn-loop`, `aidlc-audit`. **Yours:** automated operations |

`aidlc-workflow-status` sits above all of it: it says where each piece of work stands and what comes next.

## How to use it

1. **Go through the twelve rows** for one project and mark each cell you rely on: *used*, *not needed* (say why) or *gap*.
2. **Start with the gaps that can hurt:** security, data and delivery before convenience.
3. **Give each gap an owner and a next step.** It is often a tool you already have, connected to a gate as a configured command.
4. **Look again** when you assess [maturity](maturity.md), and when the product changes kind, for example when it starts to use a model
   of its own. The "Data & AI" row then matters a great deal more.

A filled cell means a skill exists, not that it was run or done well. The evidence for that is in the spec folders and the gate log.
