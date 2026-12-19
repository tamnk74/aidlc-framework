---
description: AI-DLC Phase 4 Launch. Rehearse the release's rollback in a throwaway worktree, or write the rollback runbook - never run a rollback on main yourself
argument-hint: "<NNN> [rehearse|runbook]"
disable-model-invocation: true
---

Rollback for `$ARGUMENTS`.

- **rehearse** (default): `rollback_rehearse.py --root <NNN>` (skill `aidlc-deployment-plan`). In a temporary worktree
  it reverts `base..rc`, checks the revert is clean and gives back the base tree, and runs the tests. Your
  checkout is not touched. Report the three results; any FAIL blocks G5 until the plan's rollback is fixed.
- **runbook**: write `operations/runbooks/rollback.md` with the `aidlc-incident-response` runbook template:
  the trigger (a failing smoke check, an error the owner sees), the exact commands (flag off and restart; or
  `git revert --no-edit <base>..<rc>` on main and restart; or the previous image tag), what happens to state
  files, how to verify (`/aidlc-smoke`), and who runs it.

The AI never runs a rollback on main, restarts the owner's instances or pushes (R9): it prepares, the owner runs.
