---
name: aidlc-adr-records
description: Architect skill, AI-DLC Phase 2 (Ideate) and any later phase. Create and maintain Architecture Decision Records (ADRs) for significant architecture and design decisions, with numbering, status lifecycle, supersession and an auto-built index. Use whenever the user or an architecture session makes a significant technical decision, asks to record or document a decision, mentions ADR, decision log, trade-offs or "why did we choose X", or after aidlc-architecture-design identifies ADR candidates, even if they never say "ADR".
---

# AI-DLC architecture decision records

AI-DLC keeps context in the repository so later sessions, and later humans, can see not just what was decided but why. An ADR is the smallest durable unit of that memory: one decision, its context, the options weighed, the choice and its consequences. Short and honest beats long and polished.

## When to write one

Write an ADR when a decision is expensive to reverse, affects several units, or someone will later ask "why did we do it this way?": architecture style, data store, integration pattern, auth approach, major library or vendor, API versioning, deployment model. Skip ADRs for routine choices that are easy to change.

## Workflow

1. **Gather the decision.** From the conversation or `architecture.md` get: the problem and forces (driven by which NFR or story), the options actually considered, the chosen option, and the main consequences. If the options or the reason are missing, ask; don't invent a justification after the fact.
2. **Create the record** with the script, which gives it the next number free in every worktree and branch (run `git fetch` first), fills the template and rebuilds the index:
   ```bash
   python3 .claude/skills/aidlc-adr-records/scripts/adr_new.py aidlc/specs/system/adr "Use PostgreSQL for order data" --status proposed
   ```
   Add `--supersedes 3` when a decision replaces ADR-0003; the script marks the old one as superseded. Then edit the new file with the real content.
3. **Write for the future reader.** Context in 3-6 sentences with the driving requirement IDs; options as a short list with a pro/con line each; the decision in one sentence beginning "We will..."; consequences split into positive, negative and follow-ups (including tasks for the breakdown).
4. **Status lifecycle**: proposed (awaiting team validation) -> accepted -> deprecated or superseded. Only the user moves a decision to accepted; leave new ones as proposed unless they say it is agreed.
5. **Keep the index current.** `adr_new.py` rewrites `README.md` in the ADR folder; if you hand-edit statuses, re-run it with `--reindex`.

## Quality bar

- The decision states the trade-off accepted, not just the winner.
- Rejected options say why they were rejected.
- Links to the requirement IDs, units, and related ADRs.
- One decision per record. If you find "and" joining two decisions, split it.
