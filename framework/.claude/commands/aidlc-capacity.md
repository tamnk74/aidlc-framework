---
description: AI-DLC Phase 1, product level. Final capacity and feasibility check of a planning round - refined effort against each team's time after ongoing work and support, other teams, dependencies, quarterly milestones, proposed roadmap
argument-hint: "[round] [the numbers, or what changed]"
disable-model-invocation: true
---

Capacity check of `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`), with the delivery manager and the Architect.

1. Take the round named, or the open one in `aidlc/product/planning/`. With none, stop and point to `/aidlc-planning`. Name the items whose assessment or
   alignment is not done, and ask whether to go on without them.
2. Run the `aidlc-capacity-check` skill. Its questions about people, ongoing work and support come first: stop after asking them.
3. Run `planning_check.py --round <round> --step capacity`. A team that is over is not fixed by changing its numbers: show the choices.
4. Show available against wanted for each team and quarter, the options where it does not fit, and the proposed roadmap. Stop: people decide what is in (R4).
   Next: `/aidlc-planning-review <round>`.
