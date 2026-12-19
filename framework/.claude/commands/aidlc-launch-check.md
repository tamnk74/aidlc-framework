---
description: AI-DLC Phase 4 Launch. Check a release against the Launch entry and exit criteria - every Launch checker, then the G4 and G5 evidence packs. Read-only
argument-hint: "<NNN> [--base <ref>]"
disable-model-invocation: true
---

Check the release of `$ARGUMENTS` against the Launch criteria. Read-only: report, don't fix.

Entry:
- `release_manifest.py check`: every PR merged and reviewed at its tier; each ticket's flag, tier, rollback
- `pipeline_check.py`: the pipeline runs least-privilege (top-level read-only token, writes per job, no AI deploy path)

Exit:
- `assurance_check.py`: full suite green on this RC; mutation re-check, no new survivors; every gap a test
- `pipeline_check.py --root <NNN> --base <base>`: pipeline and container changes read by a person
- `migration_check.py`: each data step labelled; irreversible ones backed up, rehearsed, decided
- `rollback_rehearse.py --verify`: the rollback path rehearsed on this RC
- `validation-main.json` (`smoke.py --ring main --record`): validation passed in production and is recorded
- `release_manifest.py check`: every flag that finished its rollout has a removal ticket

Report one table (criterion, check, result, first finding, who fixes it), then run
`aidlc_gate.py G4 --root <NNN>` and `aidlc_gate.py G5 --root <NNN>`. Name the command that fixes the first
blocker. Never record a gate. When everything passes and the flag is fully on: the release goes to Curate.
