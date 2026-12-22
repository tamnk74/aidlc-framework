---
description: AI-DLC Phase 3 Develop. Mutation gate - check the tests of each critical (Tier 3) module the change touches fail when its logic is broken
argument-hint: "<NNN> <T-nnn> | <file ...>"
disable-model-invocation: true
---

Run the mutation gate for `$ARGUMENTS`, with the `aidlc-mutation-gate` skill.

1. With a ticket: `mutation_check.py --root <NNN> --ticket <T-nnn> --base main` (the critical modules the change
   touches; none means the gate does not apply). With files: `mutation_check.py --files <file ...>`.
2. The built-in tool (TypeScript with Vitest) works in a temporary copy, never `src/`; other stacks use `[develop] mutation_command`.
   "No mutation tool covers it" is a FAIL: say so, never treat it as a pass. Report the score per module and each survivor (line, mutation).
3. For each survivor say whether it is a missing test (propose the test, named with its criterion or TM-nnn) or an
   equivalent mutant (say why). Do not write the tests in this command unless asked; never lower `mutation_min`.
