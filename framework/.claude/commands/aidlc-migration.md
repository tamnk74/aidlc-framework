---
description: AI-DLC Phase 4 Launch, step 3. Plan data and infrastructure steps - KESTREL_*_FILE state, flag names, the container volume - as expand, backfill, switch, contract; label reversible or irreversible
argument-hint: "<NNN>"
disable-model-invocation: true
---

Data and infrastructure steps for `$ARGUMENTS`, as the Architect, with the `aidlc-state-migration` skill.

1. Collect the migrations: the `## Migrations` section of each plan in the release, and any changed code that reads
   or writes a `KESTREL_*_FILE`. Kestrel has no database; it never migrates the user's kubeconfig or gcloud config.
2. Write `operations/release/migrations.md`, one row per step (MIG-n): expand, backfill, switch or contract;
   reversible yes/no with its Down step. Contract never ships in the same release as its expand.
3. Irreversible: a backup the code takes before rewriting, a rehearsal on a copy of real-shaped data, and the
   owner's decision `Decided by: <name> on <date>`, recorded only on hearing it (R4). Reviewed at Tier 3.
4. `migration_check.py --root <NNN>`. Infrastructure changes (Dockerfile, compose): `/aidlc-pipeline`.
   Next: `/aidlc-release-plan <NNN>`.
