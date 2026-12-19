---
description: AI-DLC Phase 5 Curate. Review the instruction file - every path, script, flag and symbol it cites exists, the safety contract copies agree, old corrections re-checked - and record the owner's scheduled review
argument-hint: "[check | review]"
disable-model-invocation: true
---

Instruction review (`$ARGUMENTS`, default review) with the `aidlc-instruction-review` skill.

1. `python3 .claude/skills/aidlc-instruction-review/scripts/instruction_check.py`; explain each FAIL (a rule
   that points at something gone) and WARN (review overdue, correction to re-check). **check** stops here.
2. **review**, with the owner: propose, as one diff to `.claude/CLAUDE.md`, the stale lines to fix or remove
   (corrections now enforced by a test or an `LR-n` become a pointer), and the lessons from post-incident
   reviews with `instruction` actions as `ALWAYS`/`NEVER` lines with `(learned <date>)`. A Forbidden or
   Mandated change is Tier 3: say so and stop for the owner's explicit decision.
3. Apply only what the owner accepts; re-run the check. Record the review row in
   `docs/aidlc/instruction-reviews.md` only when they did the review (R4).
