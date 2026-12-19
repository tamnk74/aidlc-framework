---
description: AI-DLC Phase 1, Gap Analysis. What is missing from the requirements, the questions to answer before design, the assumptions to validate, and the ambiguity figure
argument-hint: "<NNN>"
disable-model-invocation: true
---

Gap analysis for `$ARGUMENTS`, as the Product Owner / Analyst (`.claude/agents/aidlc-po-agent.md`).

1. Check that `inception/requirements.md` exists (a draft is enough). If not, stop and point to
   `/aidlc-analyze <NNN> requirements`. If G2 is approved, a change goes through `/aidlc-cr` (R3).
2. Run the `aidlc-gap-analysis` skill: the lint (`gap_check.py`), the lenses, each gap routed to a
   question with an owner, a proposed requirement, an assumption to validate, a risk or out of scope.
3. Run `aidlc-question-sweep` on the questions that block design and the unvalidated assumptions.
4. Show the high gaps, then the ranked list of questions to ask before design begins, with owners.
   Stop for the person's answers. Questions for others go to `/aidlc-validate <NNN>`.
