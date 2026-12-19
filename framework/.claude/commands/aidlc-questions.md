---
description: AI-DLC Phase 1. Find the clarifying questions the analysis missed, from every role's perspective and a fresh-context analyst
argument-hint: "<NNN> [for <stakeholder>]"
disable-model-invocation: true
---

Question sweep for `$ARGUMENTS`, as the Product Owner / Analyst (`.claude/agents/aidlc-po-agent.md`).

1. Resolve the feature folder. It needs at least `inception/intent.md`.
2. Run the `aidlc-question-sweep` skill: the perspective sweep, then the
   `aidlc-analyst-independent-agent` sub-agent with only the feature folder as input, then merge,
   cut what is already asked or answered, rank and assign owners.
3. Ask the top questions (at most 8) and stop. With `for <stakeholder>`, write them as a list that
   person can be sent instead.
4. Record the answers in `questions.md`; open ones become `OQ-n` with an owner.
