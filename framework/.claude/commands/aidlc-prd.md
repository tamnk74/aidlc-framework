---
description: AI-DLC Phase 1, product level. Write the PRD of a product or an initiative with several features - problem, users, objectives with numbers, capabilities, first release, out of scope, assumptions to test
argument-hint: "<the idea or an initiative> [what to revise]"
disable-model-invocation: true
---

PRD for `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Given a feature number (`003`): that feature's document is the Requirements Brief. Point to `/aidlc-brief <NNN>` and stop.
2. Resolve the initiative in `aidlc/product/`, or name a new folder and say which. Read `market-research.md` when it exists.
3. Run the `aidlc-product-requirements` skill. Its questions come first: stop after asking them, and draft once they are answered.
4. Run `product_check.py --root <initiative> --only prd` and fix every FAIL at its cause. Never invent a number to pass.
5. In a planning round (`aidlc/product/planning/<round>/round.md` lists it), also fill in Business value, Proposed solution and user journey, Systems and
   integrations and Timeline, and run `python3 .claude/skills/aidlc-planning-round/scripts/planning_check.py --item <initiative> --step prd`.
   `Reviewed with: <person> on <date>` is written only when that review took place.
6. Show the summary and stop. The status changes only on the Product Owner's own words (R4). Next: `/aidlc-epics <initiative>`, or in a round
   `/aidlc-assess <initiative>`.
