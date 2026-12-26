---
name: aidlc-roadmap-priorities
description: Product Owner skill, AI-DLC Phase 1 (Analyze), product level, and Phase 5 (Curate) when priorities change. Rank the epics of every initiative and the picks from the improvement backlog in one roadmap, scored by reach, impact, confidence and effort (RICE) with the evidence behind each number, placed in now, next or later instead of invented dates, with dependencies respected and a written reason wherever the order departs from the score, and the arithmetic checked by a script; the Product Owner sets the final order. Use whenever the user asks to prioritize or rank features, epics or a backlog, for a product roadmap, RICE, WSJF, ICE or MoSCoW scoring, impact versus effort, "what should we build first", "what comes next quarter", "we cannot do all of this", even if they only say "help me prioritize". For the build order of tasks inside one feature, use aidlc-task-breakdown.
---

# AI-DLC roadmap and priorities (Phase 1: Analyze, product level)

A score does not decide what to build. It makes people say out loud how many users they think there are, how sure they
are, and why they disagree. The Product Owner sets the order; this skill makes sure the order has reasons.

Owner: the Product Owner (`.claude/agents/aidlc-po-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `aidlc/product/*/epics.md`, the objectives in each `prd.md`, and `docs/aidlc/improvement-backlog.md`.
**Output:** `aidlc/product/roadmap.md`, in the format of `references/roadmap-template.md`. There is one roadmap for the
product: two ranked lists mean nobody knows which one counts.

## Steps

1. **List the candidates.** Every epic that is not finished, and the backlog items the Product Owner picks. Anything left out goes under
   `Not planned` with its reason, so it is not raised again from nothing. A security problem or a legal duty is not a candidate: it is `now`, with that as its reason.

2. **Fill in the numbers with the person.** Suggest a value for each and say where it comes from; ask about the ones you had to guess.
   - **Reach** is a count per quarter from analytics or the research, in one unit for every row. "Everyone" is not a number.
   - **Impact** is on the objective the epic serves, not on how much somebody wants it.
   - **Confidence** follows the evidence: only a guess is 50%, whoever made it.
   - **Effort** is in bolts, from the sizes of the stories. Ask the Architect or a developer about anything unfamiliar.

3. **Score and sort.** Work out each score, sort by it, and run the check, which does the sums again:

   ```bash
   python3 .claude/skills/aidlc-product-requirements/scripts/product_check.py --only roadmap
   ```

4. **Then disagree with the score where you have a reason.** Good ones: another epic depends on it, it tests the riskiest assumption, a
   contract or a law sets a date, two things are cheaper together. Write it in `Why this place`. "The director wants it" is
   a reason too; write it as it is.

5. **Place each in now, next or later.** `now` holds three at most. Give a date only for something fixed from outside, with who fixed it.
   Forecasts belong to `aidlc-delivery-metrics`, once there is a measured pace.

6. **Look at what the order hangs on.** Take the top three. Would they change if the least certain number were half as big? Write the answer under
   `## What the order hangs on`. If it would, the next step may be to find that number out, which is cheaper than building the wrong epic.

## Present it

Show the top five with their scores, every place where the order departs from the score and why, what the order hangs on, and what is not planned.
Then stop. The Product Owner moves what they want; write their reasons in their words, note it under `Changed since last time`, and set
`Status: Approved by <name> on <date>` when they say so (R4). Next: `/aidlc-new <initiative>/EP-n` for the first item.

## Judgment calls

- **No usage numbers yet:** estimate the reach, set the confidence to 50% and say where the estimate comes from. The order is still useful; the
  scores are not worth quoting to anyone.
- **Everything scores about the same:** the scores cannot decide it. Go by dependencies, then by what teaches you most.
- **Another method is asked for** (WSJF, MoSCoW): rank with it in the conversation if they prefer, and keep this table as the record,
  with the method named in `Why this place`.
- **Re-rank** after a release, after the research changes, and at the review in Curate. Keep the old order under `Changed since last time`.
