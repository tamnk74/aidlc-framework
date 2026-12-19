---
description: Change a frozen AI-DLC spec (after G2) through a change request. Impact first, then a person decides
argument-hint: "<NNN> <what must change and why>"
disable-model-invocation: true
---

Change request for `$ARGUMENTS`, as the Product Owner. Run the `aidlc-change-request` skill:

1. Find the IDs that change, then run `cr_tool.py impact` to list every artifact, test case and task they touch.
2. Present the impact and stop. The Product Owner decides (plus the Architect when a contract changes).
3. Only after the decision, each owning role edits its own artifact (R2), and `cr_tool.py check` and the
   downstream checks are run again.
