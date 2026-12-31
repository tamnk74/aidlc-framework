---
description: AI-DLC Phase 1, product level. Detailed alignment with the business owner after the technical assessment - solution, MVP and scope, business rules, constraints, priority, timeline, quarterly deliverables, open decisions; skipped when already agreed
argument-hint: "<initiative> [the answers, or where it was already agreed]"
disable-model-invocation: true
---

Business alignment of `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Read `prd.md` and `assessment.md` in `aidlc/product/<initiative>/`. With no assessment, stop and point to `/aidlc-assess <initiative>`.
2. Already agreed with the business owner on these facts? Ask who, when and where, write the short form, and go to 4.
3. Run the `aidlc-business-alignment` skill. It stops with the agenda and the questions for the meeting; record the answers as given, with who gave them.
4. Run `planning_check.py --item <initiative> --step alignment`, and `product_check.py --root <initiative>` when the PRD changed. Fix every FAIL at its cause.
5. Show the MVP, the quarterly deliverables and the decisions still open, and stop. `Approved by` needs the business owner's own agreement (R4).
   Next: `/aidlc-capacity <round>`, or `/aidlc-epics <initiative>` outside a round.
