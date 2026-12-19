---
description: AI-DLC Phase 4 Launch and Phase 5 Curate. List rollout flags with owner, removal date and state; find stale ones; add the removal ticket for each flag that is fully on
argument-hint: "[NNN]"
disable-model-invocation: true
---

Flags for `$ARGUMENTS` (every feature when none is named).

1. Read each ticket's `Flag:` line and each `operations/release/flags.md`. Permanent product flags (`--read-only`,
   `--allow-deletes`, ...) are listed apart and never scheduled for removal.
2. `release_manifest.py check --root <NNN>` for the rules: a rollout flag has an owner and a removal date; a
   flag fully on has a removal task.
3. Report a table: flag, ticket, owner, remove by, state, removal task, stale (past its date, or fully on for more
   than two weeks). Stale flags are debt: a reader cannot tell which path is real.
4. For each flag fully on without a removal task, propose the task row for `construction/tasks.md` (removing the
   flag and its dead branch, with its tests) and add it when the owner agrees: a ticket of its own.
