---
description: AI-DLC Phase 1, product level. Break a PRD or any complex request into epics and user stories, each epic one outcome that becomes one feature, with priorities, dependencies and an order
argument-hint: "<an initiative, or the complex request> [EP-n to revise]"
disable-model-invocation: true
---

Epics for `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Given a feature number (`003`): its stories are written with `/aidlc-analyze <NNN> stories`. Say so and stop.
2. Resolve the initiative in `aidlc/product/`, or name a new folder for a request that has none. A PRD is the best input but not required.
3. Run the `aidlc-epic-breakdown` skill: the user's path, the epics, the stories, the order.
4. Run `product_check.py --root <initiative> --only epics` and fix every FAIL at its cause.
5. Show the epics in a table with the suggested first one and the split you were least sure of. Stop. The status changes only on the Product
   Owner's own words (R4). Next: `/aidlc-roadmap`, or `/aidlc-new <initiative>/EP-n`.
