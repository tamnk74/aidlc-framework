---
name: aidlc-state-migration
description: Architect and Developer skill, AI-DLC Phase 4 (Launch), evidence for Gate G5. Plan data and infrastructure changes so each step can be undone, using expand, backfill, switch and contract across releases, label every migration reversible or irreversible, and for an irreversible one require a backup, a rehearsal and a person's decision, then check the release's migrations with a script. Data here means schemas, local state files, option and flag names, and volumes. Use whenever a change alters a state file's shape, renames a flag or option, moves where data is kept, drops a field, or the user says migration, schema change, data change, backfill, expand and contract, or parallel change, even if they only say "will old data still load?".
---

# AI-DLC data and infrastructure changes

A bad code change is reverted in a minute. A bad data change may not be revertible at all, because the old shape is gone. So data changes get the highest care, and the way back is decided before the change ships.

**What counts as data.** Database schemas, local state files, volumes, and the names of CLI flags and options users put in scripts and deployment files. Configuration the product must never write (see the project's Forbidden rules) is never migrated. Name the state-file pattern in `[develop] state_file_pattern` of `aidlc/config.toml` so the check can spot an undeclared change.

## Expand, then contract

Each step is small and can be reverted on its own:

1. **Expand**: the new field (or file, or flag name) appears alongside the old. The code reads both and writes both, or writes the new one while still reading the old. A user who rolls back keeps working.
2. **Backfill**: existing data gets the new field, on read or once at start, idempotently. Verify on a copy of real-shaped data.
3. **Switch**: reads move to the new field. The old one is still written for one release.
4. **Contract**: the old field, reader or flag alias goes, **in a later release**, once nothing reads it. Removing it is a ticket of its own.

## Workflow

1. **Find the migrations**: every `## Migrations` section of the release's plans, plus any changed code that reads or writes a state file.
2. **Write `operations/release/migrations.md`**, one row per step: ID (`MIG-n`), ticket, what, step, reversible yes/no, Down (how to undo it), and for an irreversible step the Backup, Rehearsal and Decided by.
3. **Reversible** (a new optional field, a new file, a flag alias): Down says what an older version does with the new data. It should be "ignores it".
   **Irreversible** (dropping a field, rewriting data in place, removing a flag alias): it needs a backup the user can restore (the file copied next to itself with the version, by the code, before it rewrites), a rehearsal on a copy of production-shaped data with the result written down, and an explicit decision by the owner: `Decided by: <name> on <date>`, written only when they say it (R4). It is reviewed at Tier 3 and never merged by an agent.
4. **Check**: `python3 .claude/skills/aidlc-state-migration/scripts/migration_check.py --root NNN`.
5. **Infrastructure** (the Dockerfile, `compose.yaml`, the volume): no IaC here, but the same rule holds. A person reads the change before it takes effect (`aidlc-pipeline-change`), and the rollback is the previous image tag.

## Rules

- Tests use disposable state files, never a real user's (Forbidden). A rehearsal uses a copy.
- The code that reads state stays tolerant: an unknown field is ignored and a missing one gets its default. That is what makes expand reversible.
- Contract never ships in the same release as its expand; the check fails it.
