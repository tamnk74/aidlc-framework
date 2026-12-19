---
description: AI-DLC Phase 4 Launch, step 4. Write the Release Plan - what ships behind which flag, the rings, the signals to widen or roll back, who pulls the trigger - and rehearse the rollback
argument-hint: "<NNN>"
disable-model-invocation: true
---

Release Plan for `$ARGUMENTS`, as Operations (`.claude/agents/aidlc-ops-agent.md`), with `aidlc-deployment-plan`.

1. Read the project-specific release plan reference of that skill, if the profile ships one, then the manifest, `flags.md`, `migrations.md`, the
   assurance result and `qa/release-readiness.md` (G4 must be approved; if not, stop).
2. Write `operations/deployment-plan.md`: the standard sections plus What ships, Rings (for example RC → preview → main
   → optional image tag; the project's own rings), the signal to widen and to roll back at each ring, who pulls the trigger (from `[people]`),
   and the rollback path: a rollout flag off, or a tested revert. Write `release-checklist.md` with owners.
3. Rehearse the rollback on the current RC: `/aidlc-rollback <NNN> rehearse`.
4. `predeploy_check.py --root <NNN>`, then tell the person to type `/aidlc-gate G5 <NNN>`. Never deploy (R9).
