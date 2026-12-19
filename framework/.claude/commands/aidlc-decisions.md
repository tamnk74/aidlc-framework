---
description: AI-DLC Phase 2 Ideate, step 1. Read the signed-off brief and list every design decision it leaves open (D-n)
argument-hint: "<NNN> [what to add, merge or drop]"
disable-model-invocation: true
---

List the design decisions for `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. Resolve the feature and check its status. G1 must be approved; if not, stop and point to `/aidlc-gate G1 <NNN>`.
   If G2 is already approved, stop: a changed decision goes through `/aidlc-cr` (R3).
2. Run step 1 of the `aidlc-design-decisions` skill: read the signed-off brief (`inception/requirements-brief.md`,
   then the detailed sources it cites: `requirements.md`, `user-stories.md`, `units-of-work.md`), earlier ADRs and the safety rules,
   then write the `## Decisions` table of `construction/design-note.md` (D-n, Drives, Tier 3, ADR needed, `open`).
3. Present the list, with what is already decided and by which ADR, and stop. Next: `/aidlc-options <NNN>`.
