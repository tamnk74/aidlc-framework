---
description: AI-DLC Phase 3 Develop. Check one ticket against the Develop entry and exit criteria - every Phase 3 checker, then the G3 evidence pack. Read-only
argument-hint: "<NNN> <T-nnn> [--base <ref>]"
disable-model-invocation: true
---

Check ticket `$ARGUMENTS` against the Develop criteria. Read-only: report, don't fix.

Entry (before the plan): `ticket_check.py --root <NNN> --ticket <T-nnn> --entry` (G2 approved, ticket Ready,
spec and contract present, tiers mapped).

Exit (before merge), each with `--base main` unless given:
- `plan_check.py --require-approved --base`: plan approved by a person before the first code commit; diff inside it
- `test_first.py check`: every criterion has a test at its level; red recorded before green
- `batch_check.py`: under the size cap; every commit names its task and model
- `tier_check.py --review`: the review record matches the tier and is signed by a person who did not write it
- `pr_review_check.py --pr <n>`, when `[review] source = "pull_request"`: approved on GitHub by such a person, on the code as it is now
- `mutation_check.py --verify`: the critical modules touched kept their mutation score
- `diff_guard.py`, `ac_test_coverage.py` and CI green

Report one table (criterion, check, result, first finding, who fixes it), then run
`aidlc_gate.py G3 --root <NNN> --scope "<T-nnn>, PR #<n>" --base main`. Everything passes: the person merges (`/aidlc-gate G3`,
then the merge they ask for). Name the command that fixes the first blocker otherwise. Never record a gate.
