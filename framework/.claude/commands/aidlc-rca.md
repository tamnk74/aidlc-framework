---
description: AI-DLC Phase 5 Curate, incident step 3. Trace the root cause from the triage to a line of code, a commit and the missing check, for the owner to accept or reject; then the fix goes through the normal pipeline
argument-hint: "<triage file or PM-nnnn> [<NNN>]"
disable-model-invocation: true
---

Root cause for `$ARGUMENTS`, with `aidlc-incident-response` section C.

1. Start from the triage draft and its hypothesis. Confirm or refute it with evidence: reproduce with a unit
   test that fails on the suspect commit (in a throwaway `git worktree add`, never the main tree),
   read the diff, and find what review and tests missed.
2. Write the cause as systems and process, not people: the code at `file:line`, the commit, the missing test or
   rule, and why review let it through (the tier, the checklist item).
3. Ask the owner to accept or reject it. Only on their words: `Root cause accepted by: <name> on <date>` in the
   post-incident review (create it with `postmortem_new.py` if there is none). Rejected: back to step 1.
4. The fix is a ticket through the normal pipeline: a bug-fix lane, `/aidlc-tickets`, test first
   (`/aidlc-tests`), review at its tier, Launch. A regression test named after the defect comes first.
5. Next: `/aidlc-pir`.
