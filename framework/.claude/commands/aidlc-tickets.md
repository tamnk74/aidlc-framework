---
description: AI-DLC Phase 3 Develop, step 1. Slice the approved spec into thin tickets, each a contract with criteria, data touched, risk tier, flag and rollback
argument-hint: "<NNN> [UOW-n | T-nnn]"
disable-model-invocation: true
---

Slice the spec of `$ARGUMENTS` into tickets, as the Developer (`.claude/agents/aidlc-developer-agent.md`) with the Architect.

1. Check the Develop entry criteria: G2 approved for the unit in `gates.md`, the unit's `spec.md` and contract
   exist, `docs/aidlc/risk-tiers.md` maps the paths. If not, stop and name what is missing (R1).
2. Run the `aidlc-ticket-contract` skill: one `construction/tickets/T-nnn.md` per thin slice, criteria copied word
   for word with the test level each needs, data touched, files, tier, flag, rollback. Split L/XL tasks.
3. Check each: `ticket_check.py --root <NNN> --ticket T-nnn`, then `ticket_check.py --root <NNN> --all`
   (no criterion left out of every ticket).
4. Show the tickets in a table (ID, what the user can do, tier, levels, flag) and stop. Next: `/aidlc-plan <NNN> T-nnn`.
