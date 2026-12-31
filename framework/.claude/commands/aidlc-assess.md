---
description: AI-DLC Phase 1, product level. Preliminary technical assessment of one initiative - feasibility, complexity, options, architecture outline, dependencies, constraints, a rough estimate with ranges, earliest start and expected go-live
argument-hint: "<initiative> [what to look at again]"
disable-model-invocation: true
---

Technical assessment of `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. Given a feature number (`003`): its options belong to `/aidlc-decisions <NNN>`. Say so and stop.
2. Read `aidlc/product/<initiative>/prd.md`. With none, stop and point to `/aidlc-prd <initiative>`. If nobody from the business has reviewed it
   (`Reviewed with:`), say so and ask whether to go on.
3. Run the `aidlc-technical-assessment` skill. Read the code and the contracts it rests on; do not estimate a system from its name.
4. Run `planning_check.py --item <initiative> --step assessment` and fix every FAIL at its cause. Never invent a number or an agreement to pass.
5. Show the summary table and what could move the date most, and stop. The status changes only on the Architect's own words (R4).
   Next: `/aidlc-align <initiative>`.
