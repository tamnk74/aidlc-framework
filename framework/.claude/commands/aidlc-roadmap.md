---
description: AI-DLC Phase 1, product level, and Phase 5. Rank the epics and backlog items in one roadmap - reach, impact, confidence, effort - in now, next or later, with a reason wherever the order departs from the score
argument-hint: "[items to add, or what changed]"
disable-model-invocation: true
---

Roadmap: `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Read every `aidlc/product/*/epics.md`, the current `aidlc/product/roadmap.md` and `docs/aidlc/improvement-backlog.md`. With no epic and no
   backlog item, stop and point to `/aidlc-epics`.
2. Run the `aidlc-roadmap-priorities` skill: suggest each number with where it comes from, ask about the guesses, score, sort.
3. Run `product_check.py --only roadmap` and fix every FAIL at its cause.
4. Show the order, where it departs from the score and why, and what it hangs on. Stop: the Product Owner sets the final order (R4).
   Next: `/aidlc-new <initiative>/EP-n` for the first item.
