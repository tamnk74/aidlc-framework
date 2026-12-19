# Deployment plan: <project>
Status: Draft | Validated on <date>
Release: <version> | Sources: architecture <date>, QA gate <date>

## Environments
| Env | Purpose | Data | Deploy trigger | Approver |
Promotion path: dev -> test -> staging -> production

## Pipeline
Stages: build -> unit tests -> static analysis and dependency scan -> package/image -> deploy to test -> integration/API tests -> deploy to staging -> smoke + performance check -> manual approval -> deploy to production -> post-deploy smoke.
Artifacts are built once and promoted; the same artifact reaches production.

## Release strategy
Chosen: <rolling | blue-green | canary 5%/25%/100% | feature flags>. Why: <NFR and risk>. Alternatives considered: ...
Abort criteria during rollout: <error rate > X% for Y min, p95 latency > Z, health check failing>.

## Migration
Approach: expand-and-contract. Steps: 1 add new columns/tables (backward compatible) 2 deploy app 3 backfill 4 switch reads 5 remove old in a later release.
Backup before: yes. Irreversible steps and recovery plan: ...

## Configuration and secrets
Per-environment config source; secrets from <store>; rotation; no secrets in the pipeline logs.

## Rollback
Trigger: ... | Steps: 1 ... 2 ... | Owner: ... | Target time: within <RTO> | Data considerations: ...
Rollback rehearsed in staging on <date>.

## Verification
Post-deploy smoke tests (list), health endpoints, key business transactions, dashboard checks.

## Monitoring
During rollout watch: <dashboards, alerts>. Details in observability.md.

## Approvals and communication
| Step | Approver | Executor | Channel |
Customer/stakeholder notice: ...

## Risks
| # | Risk | Likelihood | Impact | Mitigation |

---
# Release checklist
**Before**: [ ] release-readiness GO [ ] all tasks done [ ] backup taken [ ] rollback rehearsed [ ] on-call confirmed [ ] runbooks current [ ] stakeholders notified
**During**: [ ] deploy per strategy [ ] watch abort criteria [ ] smoke tests [ ] approvals logged
**After**: [ ] dashboards normal for <time> [ ] known issues published [ ] retro scheduled [ ] feedback channel open
