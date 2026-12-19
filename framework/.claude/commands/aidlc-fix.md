---
description: AI-DLC bug-fix lane. Reproduce as a failing test tagged with the DEF or criterion ID, fix, then G3
argument-hint: "<DEF-nnnn or NNN/DEF-nnnn or a description of the bug>"
disable-model-invocation: true
---

Bug fix for: $ARGUMENTS. This is the bug-fix lane (framework section 9), as the Developer.

1. Find the defect (`aidlc/specs/*/qa/defects/`) or the acceptance criterion the bug breaks. If neither
   exists, ask QA to log a defect first (`aidlc-test-execution`); a security bug also gets a threat row.
2. On a branch of its own, write a test that fails and that names the DEF or criterion ID. Run it and show
   the failure.
3. Fix the code until it passes, run the service's checks, then `aidlc-code-review`.
4. Stop for G3 (`/aidlc-gate G3 <NNN> DEF-nnnn`). Mark the defect `fixed`, never `closed`: QA re-runs the
   test case and closes it (R7).
