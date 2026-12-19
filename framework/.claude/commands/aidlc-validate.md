---
description: AI-DLC Phase 1, Human Review and Stakeholder Validation. Strike what the sources do not support, read the requirements back to each stakeholder, and resolve conflicts as recorded decisions
argument-hint: "<NNN> [stakeholder]"
disable-model-invocation: true
---

Stakeholder validation for `$ARGUMENTS`: the Analyst prepares, the Product Owner
(`.claude/agents/aidlc-po-agent.md`) decides.

1. Check that `inception/requirements.md` exists. If not, stop and point to `/aidlc-analyze <NNN> requirements`.
2. Run the `aidlc-stakeholder-validation` skill: the human review with the person (strike, correct,
   add), then a read-back per stakeholder (or the one named), then each conflict as a decision
   (`DEC-n`) by its named owner. Stop at each: never record a confirmation or decision nobody gave (R4).
3. Run `brief_check.py --validation` and fix what it reports.
4. Summarise confirmed, struck, changed and decided, and what is still open. Next: `/aidlc-analyze <NNN> stories`, then `/aidlc-brief <NNN>`.
