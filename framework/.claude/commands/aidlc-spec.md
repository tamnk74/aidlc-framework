---
description: AI-DLC Phase 2 Ideate. Agent-executable spec for one unit (goal, files, interfaces, criteria, safety rules, out of scope, done when), checked against the repo
argument-hint: "<NNN> <UOW-n>"
disable-model-invocation: true
---

Write the spec for `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. Check the unit's inputs: chosen decisions, the contract (`/aidlc-contract`), the screens for a UI unit, and
   QA's test cases. Name what is missing; write what can be written, and list the rest under Open questions.
2. Run the `aidlc-agent-spec` skill. Read every file the spec will mark `change` before planning it.
3. Run `spec_check.py --root <feature> --unit <UOW-n>` and fix every FAIL.
4. Present the spec. It is ready only with `Open questions: None.` Next: `aidlc-task-breakdown` through
   `/aidlc-ideate <NNN> plan`, then `/aidlc-ideate-check <NNN>`.
