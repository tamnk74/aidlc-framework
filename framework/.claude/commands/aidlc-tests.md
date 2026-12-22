---
description: AI-DLC Phase 3 Develop, step 4. Write the tests from the ticket's criteria at the level each needs, and record that they fail before the code
argument-hint: "<NNN> <T-nnn>"
disable-model-invocation: true
---

Tests first for `$ARGUMENTS`, as the Developer.

1. `plan_check.py --root <NNN> --ticket <T-nnn> --require-approved` must pass: no approved plan, no tests (R1).
2. Run the `aidlc-tdd-acceptance` skill on the plan's Test surface: one test or more per criterion, at the ticket's
   level (unit, int, contract for a route's shape, e2e; where each lives is `[develop.levels]` in `aidlc/config.toml`),
   each named with its criterion ID (and `TC-nnn` when it automates a QA case). Touch no implementation file.
3. Run them and record the failure:
   `test_first.py record-red --root <NNN> --ticket <T-nnn> -- <the test command>`.
   It refuses a run that passes; a test that passes before the code proves nothing. Show why each test fails.
4. `test_first.py check --root <NNN> --ticket <T-nnn>` lists each criterion's tests. Stop. Next: `/aidlc-build <NNN> <T-nnn>`.
