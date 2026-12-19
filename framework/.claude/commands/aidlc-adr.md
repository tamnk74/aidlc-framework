---
description: AI-DLC Phase 2 Ideate, step 3. Record the person's choice for a decision and write its ADR
argument-hint: "<NNN> <D-n> <option chosen and why>"
disable-model-invocation: true
---

Record a design choice for `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. The choice must come from the person in this conversation: the option and their reason. If the arguments name
   no option, show the decision with its recommendation and the critic's case, and ask. Never choose (R4).
2. Run step 4 of the `aidlc-design-decisions` skill: write `Chosen by: <name> on <date>`, set the row to `chosen`.
3. When the row says `ADR needed: yes`, run `aidlc-adr-records` from the note's context, options and choice, as
   `proposed`, and put its ID in the row. It becomes `accepted` only when the Architect says so.
4. Run `decisions_check.py`. Report what is still `open` or `proposed`, and the next step: more decisions, or
   `/aidlc-diagram`, `/aidlc-contract`, `/aidlc-prototype` for a UI.
