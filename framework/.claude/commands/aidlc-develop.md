---
description: AI-DLC Phase 3 Develop. Run one ticket end to end - slice, plan, approve, tests first, build, review at the tier - stopping at each human step
argument-hint: "<NNN> [T-nnn]"
disable-model-invocation: true
---

Phase 3 Develop for `$ARGUMENTS`, as the Developer (`.claude/agents/aidlc-developer-agent.md`). One ticket per run.
Each step is also its own command; this one runs them in order and stops where a person must act.

1. **Entry** (R1): G2 approved for the unit. No tickets yet: `/aidlc-tickets <NNN>` and stop for the person to
   pick one. Otherwise take the named ticket, or the next ready one (dependencies done).
2. **Plan** (`/aidlc-plan`): the plan from the repo, checked; **stop until a person approves it** (R4).
3. **Tests first** (`/aidlc-tests`): tests at the ticket's levels, named with the criterion IDs; red run recorded.
4. **Build** (`/aidlc-build`): attended, or `aidlc-coder-agent` in a worktree for Tier 1-2 work; green run
   recorded; the baseline check; small commits with `Task:` and model trailers; `batch_check.py` under the cap.
5. **Review** (`/aidlc-review`): tier, AI pre-review, mutation gate on Tier 3, the review record; **stop for a
   person who did not write the change** (R6).
6. **Gate**: `/aidlc-develop-check <NNN> <T-nnn>`, then tell the person to type `/aidlc-gate G3 <NNN> <T-nnn>`.
   After G3, `aidlc-delivery-report`; the merge happens only when the person asks.

Never weaken a test to make it pass (R8). After two failed repair attempts at the same check, stop and report.
Side tasks at any time: `/aidlc-refactor`, `/aidlc-debug`, `/aidlc-explain`, `/aidlc-mutate`.
