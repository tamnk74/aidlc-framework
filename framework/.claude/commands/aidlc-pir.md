---
description: AI-DLC Phase 5 Curate, incident step 5. Complete the post-incident review with the AI checklist - which agent, which model, what review missed, what a human verified - and actions that become rules, skills, evals, docs or backlog items
argument-hint: "<PM-nnnn file or NNN>"
disable-model-invocation: true
---

Complete the post-incident review for `$ARGUMENTS` with `aidlc-incident-response` section C.

1. Fill in timeline, detection, impact and mitigation from the triage and the owner's account; ask for what
   is missing, never invent it.
2. **AI involvement.** For every commit the review names, `git show -s` it: if it says `Co-Authored-By: Claude`,
   fill `## AI involvement` (agent, model, task source, review tier and reviewer, what review missed, what a
   human verified, from the review record in `construction/evidence/`). Otherwise write `None.`
3. **Actions**, each with an owner, a due date and a type: prevent, detect, mitigate, process, or the learn
   loop's rule, skill, instruction, eval, doc, backlog. An incident involving an agent has at least one rule,
   skill, instruction or eval action.
4. `python3 .claude/skills/aidlc-incident-response/scripts/pir_check.py --pm <file>` until it passes.
5. Set `Status: done` only when the owner agrees the review is complete. Then `/aidlc-learn` for the rule and
   eval actions, `/aidlc-docs` for the doc actions, and backlog items into `docs/aidlc/improvement-backlog.md`.
