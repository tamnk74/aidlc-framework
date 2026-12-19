---
title: Bug fix
description: Reproduce as a failing test, fix, review, and let QA close it.
---

**When:** a defect (`DEF-nnnn`), an incident action, or a criterion that the code breaks.

1. `/aidlc-fix DEF-0004` (or describe the bug). If there is no defect and no criterion, QA logs one first.
2. On `fix/<slug>`, Claude writes a test that fails and names the `DEF` or criterion ID, and shows the failure.
3. The fix, the checks, then Claude's code review.
4. G3: `/aidlc-gate G3 003 DEF-0004`.
5. The developer marks the defect `fixed`, never `closed`. QA re-runs the test case and closes it (R7).

A bug that escaped (found after release) is logged with `--escaped` and a `--class`, so
the learn loop can count it. After the fix, `/aidlc-learn DEF-0004` asks what would have caught it: a
learned review rule, a test or a line in the instruction file. See [When something breaks](/aidlc-framework/operate/incidents/).

A security bug also gets a threat row (`TM-nnn`) and a security test case; see [Spike and security fix](/aidlc-framework/lanes/spike-and-security/).
