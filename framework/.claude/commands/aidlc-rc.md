---
description: AI-DLC Phase 4 Launch, step 1. Collect the merged work in the release candidate - commits, tickets, tiers, flags, rollbacks - draft the release notes, check the Launch entry criteria
argument-hint: "<NNN> [--base v1.2.0] [--version v1.3.0]"
disable-model-invocation: true
---

Collect the release candidate of `$ARGUMENTS`, with the `aidlc-release-candidate` skill.

1. The RC is the current branch's HEAD unless named; the base is the last `v*` tag, else `main`. Say both.
2. `release_manifest.py build --root <NNN>`: writes `operations/release/manifest.md` and, the first time,
   `operations/release/flags.md`.
3. `release_manifest.py check --root <NNN>`: every code commit names a ticket or defect; every ticket has its
   tier, flag and rollback, an approved G3 row and a signed review record; rollout flags have an owner and a
   removal date. A FAIL goes back to Develop with the ticket named; do not fix it here.
4. Show the manifest's ticket table and the draft release notes, and ask the owner to edit the notes. Also run
   `pipeline_check.py` for the entry criterion "the pipeline runs least-privilege". Next: `/aidlc-assure <NNN>`.
