---
name: aidlc-deployment-plan
description: Operations skill, AI-DLC Phase 4 (Launch), evidence for Gate G5. Plan the deployment and release of an AI-DLC project for the Operations phase, covering environments and promotion path, CI/CD pipeline stages, release strategy (rolling, blue-green, canary, feature flags), database migration approach, configuration and secrets, rollback plan, verification and approvals, plus a pre-deploy gate script. Use whenever the user asks for a deployment plan, release plan, CI/CD design, rollout or rollback strategy, go-live checklist, environment setup, or "how do we ship this", even if they only say "deploy it".
---

# AI-DLC deployment plan

Operations begins where QA's release gate ends. A good deployment plan makes shipping boring: every step is defined, reversible, and verified before users feel it. It must follow from the architecture (topology), the NFRs (availability, recovery targets) and the QA evidence, and it needs explicit human approval gates, because production changes are the part of the lifecycle where an AI should prepare and a person should decide.

## Stage 1: Load context

Read the project config first (`python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py get environments`, `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py get services`, `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py get repositories`): it lists the environments with their domain, base URL and deploy command, the deployable services with ports, and the repositories a release touches. An environment with `ai_may_deploy = false` is never deployed by the AI (R9); use its `deploy_command` as the step a person runs. Then read `aidlc/specs/NNN-slug/construction/architecture.md` (deployment topology, failure modes), ADRs, the repo's real deploy path (the environments' `deploy_command`, CI in `.github/workflows/`, and what the project's `CLAUDE.md` says is real or theory only), `aidlc/specs/NNN-slug/inception/requirements.md` (availability, RTO/RPO, compliance), `aidlc/specs/NNN-slug/construction/tasks.md` (migrations, flags, infra tasks), and `aidlc/specs/NNN-slug/qa/release-readiness.md`. If the architecture or QA gate is missing, say what the plan will lack; don't invent topology.

## Stage 2: Clarify (then stop)

Ask only what is open, numbered with options and defaults (`references/deployment-questions.md`): hosting and CI/CD tooling, environments that exist, release frequency, preferred strategy, acceptable downtime window, who approves production changes, database migration constraints, compliance and change-management requirements, on-call coverage at release. Offer "use defaults", then wait.

## Stage 3: Draft the plan

Write `aidlc/specs/NNN-slug/operations/deployment-plan.md` using `references/deployment-template.md`. It must contain these sections (the gate script checks the headings): **Environments**, **Pipeline**, **Release strategy**, **Migration**, **Configuration and secrets**, **Rollback**, **Verification**, **Monitoring** (what to watch during rollout; details come from aidlc-observability-slo), **Approvals and communication**, **Risks**. Principles:

- Choose the strategy that fits the NFRs: stricter availability and faster rollback needs favor blue-green or canary with automated health checks; low-risk internal tools can use rolling deploys. Say why, and what the alternative costs.
- Database changes use expand-and-contract so the previous version still works against the new schema; never couple an irreversible migration to the release without a stated recovery plan.
- Rollback is a tested procedure with a trigger ("error rate above X for Y minutes"), steps, owner and a time target within the RTO, not a hope.
- Secrets come from the secret store; configuration is per environment and versioned.
- Production steps list who approves and who executes.

Also produce `aidlc/specs/NNN-slug/operations/release-checklist.md` (pre-deploy, deploy, post-deploy, with owners) from `references/deployment-template.md`.

## Rings, signals and a rehearsed rollback

If the project ships `references/<project>-release-plan.md`, read it before drafting. Progressive delivery means rings or environments that the project names in its plan (for example the RC under the suites, then staging, then production, then an optional image tag). Each one has a widen signal and a roll-back signal, and the smoke check (`aidlc-release-validation`) is the automatic trigger. The rollback path is a rollout flag turned off or a **tested revert**. Rehearse it on the current RC before G5. The script works in a throwaway worktree, never your checkout:
```bash
python3 .claude/skills/aidlc-deployment-plan/scripts/rollback_rehearse.py --root NNN [--base v1.2.0]
```
It reverts `base..rc`, checks the revert applies cleanly and gives back the base tree, and runs the tests on it. G5 reads the record with `--verify`.

## Stage 4: Gate and hand over

Run the pre-deploy check:
```bash
python3 .claude/skills/aidlc-deployment-plan/scripts/predeploy_check.py --root aidlc/specs/NNN-slug
```
It verifies that all tasks are done, the release-readiness report says GO and is not older than the latest results, no Critical or Major defects are open, the plan has the required sections, and a runbook and SLO document exist. Exit code 1 means not ready. Report failures with the owner who must act, and keep the human approval explicit: this is the evidence for Gate G5 Deployment Approval. Record the release approver's decision in `aidlc/specs/NNN-slug/gates.md` only when they state it.

When the user asks for pipeline or infrastructure code (CI workflow, Dockerfile, IaC), write it from the plan and the repo's existing conventions, but never execute deployments or change live infrastructure; give the commands for a person to run after approval.
