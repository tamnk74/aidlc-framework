---
name: aidlc-question-sweep
description: Analyst skill, AI-DLC Phase 1 (Analyze), before drafting and again before Gate G1. Generate the clarifying questions the analysis might have missed, by sweeping the intent and draft requirements through every downstream role's eyes (end user, designer, architect, developer, QA, operations, security) and the gap lenses, plus a fresh-context independent analyst sub-agent that never saw the conversation; then de-duplicate against what was already asked, rank by how much the answer would change the solution, give each an owner and a suggested default, and ask the person the top few. Use whenever the user asks "what am I missing", "what else should we ask", "what questions should I ask the stakeholder", wants a second pair of eyes on requirements, a pre-sign-off check, interview questions for a stakeholder, or feels the requirements are too thin, even if they only say "anything else?".
---

# AI-DLC question sweep (Phase 1: Analyze)

The questions an analyst asks come from what they already understand, so the ones that matter most
are often the ones nobody thought to ask. This skill looks for them on purpose, from two directions:
**perspectives** (how each later role will read the spec, and what it will need that is not there)
and **fresh eyes** (an independent sub-agent that reads only the files, not the conversation).

Owner: the Analyst / Product Owner (`.claude/agents/aidlc-po-agent.md`). Framework and rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**When:**
- after the first round of answers in `aidlc-requirements-analysis` and before its draft: questions
  that change the shape of the solution are cheapest here;
- again before G1, once stories and the gap analysis exist: the ones that only show up in detail.

**Writes:** a new round in `inception/questions.md`, and unanswered questions in the Open questions
table of `inception/requirements.md` (`OQ-n`, with an owner).

## Steps

1. **Perspective sweep.** Read `references/perspectives.md`. For each perspective, read the intent
   and requirements as that role and write down what they would ask. Then walk the lenses in
   `.claude/skills/aidlc-gap-analysis/references/gap-lenses.md` marked "always" (all of them for
   a feature). Use the README and the code (or `aidlc-knowledge-hub`) to drop questions the product
   already answers.

2. **Fresh eyes.** Dispatch the `aidlc-analyst-independent-agent` sub-agent with the feature folder
   as its only input. Do not paste the conversation into its brief: its value is that it has not seen
   it. It returns up to 15 questions and a `questions=<n> blocking=<n>` line.

3. **Merge and cut.** Put both lists together. Remove:
   - questions already asked in `questions.md` or listed in Open questions;
   - questions the sources, the README or the code answer (cite the answer instead, and if it
     changes a requirement, say so);
   - questions whose answer would change nothing anyone builds or tests.

   Merge near-duplicates and keep the sharper wording.

4. **Rank.** Order by what a wrong guess costs:
   1. changes the **shape** of the solution, the scope, or collides with a project rule (`blocking`);
   2. changes a **requirement or an acceptance criterion**;
   3. a **detail** with a safe default.

   Give each an owner (PO, a named stakeholder, the Architect for a technical constraint) and, where
   one is safe, a suggested default.

5. **Ask.** Show the person the top questions (at most 8 in one round), in the format of
   `aidlc-requirements-analysis` stage 2: numbered, grouped by theme, 2-4 options with a
   `(suggested)` default, and "Reply 'use defaults' to accept the suggestions as assumptions."
   Questions for someone who is not in the conversation become a short list they can be sent, with
   the context each needs. **Stop after asking.**

6. **Record.** Write the round into `questions.md` (question, options, answer, date, and who
   answered). An answered question updates the requirements through `aidlc-requirements-analysis`
   (the source of the change is the question). An unanswered one becomes an `OQ-n` row with its
   owner; a defaulted one becomes an assumption (`A-n`) that names the question.

## Present it

Lead with the blocking questions. Say how many questions the sweep found, how many it dropped as
already answered and why, and how many the independent check found that the perspective sweep did
not. That last number tells the person whether the analysis had blind spots.

## Judgment calls

- **The person is the only stakeholder** (as in Kestrel, where the repo owner is PO and user):
  still ask; the sweep is about what nobody has thought of yet, not about who to ask.
- **Too many questions:** the intent is too big or too vague. Ask the blocking ones only and
  propose narrowing the scope.
- **A question is technical** ("SSE or polling?"): it belongs to the Architect in Phase 2. Record it
  as an Open question owned by the Architect, and ask the person only what they need to decide now
  (for example, how fresh the data must be).
