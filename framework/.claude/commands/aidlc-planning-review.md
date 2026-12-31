---
description: AI-DLC Phase 1, product level. Internal review at the end of a planning round - for each initiative ready, ready with conditions or not ready, the conditions with owner and date, and the decisions the meeting has to take
argument-hint: "[round]"
disable-model-invocation: true
---

Planning readiness of `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Take the round named, or the open one in `aidlc/product/planning/`. For the release of a feature (G4) this is the wrong command: point to `/aidlc-gate G4 <NNN>`.
2. Run `planning_check.py --round <round>`. Fix what can be fixed at its cause; the rest becomes a condition or a `not ready`.
3. Run the readiness review of the `aidlc-planning-round` skill and write `planning/<round>/readiness.md`. Then run the check with `--step readiness`.
4. Show the verdicts, the conditions with their owners and dates, and the decisions the meeting has to take, most important first. Stop: the people
   named in the round decide, and each verdict is only a proposal until they do (R4).
5. After the meeting, record what was decided and by whom. Next for each ready initiative: `/aidlc-epics <initiative>`.
