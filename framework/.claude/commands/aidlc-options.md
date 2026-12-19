---
description: AI-DLC Phase 2 Ideate, step 2. Two or three options per decision with trade-offs and failure modes, then a fresh-context critic argues against the favourite
argument-hint: "<NNN> [D-n ...]"
disable-model-invocation: true
---

Generate and challenge the options for `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. Read `construction/design-note.md`. Take the decisions named, or else every decision still `open`.
   If there is no design note, stop and point to `/aidlc-decisions <NNN>`.
2. Run steps 2 and 3 of the `aidlc-design-decisions` skill: per decision, an options table (approach, pros, cons,
   failure modes, complexity, verdict, a reason for every rejection), then dispatch `aidlc-design-critic-agent` in
   challenge mode, one decision per dispatch, in parallel, and write its case under "Against the favourite".
3. Run `decisions_check.py` and fix what it reports.
4. Present each decision as: recommendation, the critic's strongest point, what would make it wrong. Stop: the
   person chooses. Next: `/aidlc-adr <NNN> D-n <option and reason>` once they have.
