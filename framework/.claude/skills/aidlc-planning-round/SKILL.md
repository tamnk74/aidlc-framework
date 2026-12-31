---
name: aidlc-planning-round
description: Product Owner skill, AI-DLC Phase 1 (Analyze), product level. Run a planning round - several initiatives taken together from a draft PRD through a technical assessment, business alignment and a capacity check to an internal readiness review, each step with its deadline and the people in it - show which item is at which step and what is late, and at the end propose for each item ready, ready with conditions or not ready, checked by a script. Use whenever the user asks for quarterly or yearly planning, a planning cycle or timeline with step deadlines, "where are we with the planning", which PRDs or assessments are still missing before a planning date, planning readiness, an internal planning review, or to prepare the items for next quarter, even if they only say "planning is due on the 22nd". For the technical assessment of one initiative use aidlc-technical-assessment, for the agreement with the business aidlc-business-alignment, for team capacity aidlc-capacity-check, for the order of epics aidlc-roadmap-priorities, and for release readiness (G4) aidlc-release-readiness.
---

# AI-DLC planning round (Phase 1: Analyze, product level)

A quarter is planned badly when each item is promised on its own: the business hears a date, the architects hear the item for the first time
a week later, and nobody adds up the people. A round takes all items through the same five steps, so that a date is only
promised after someone has looked at how, how much and who.

| Step | Question it answers | Document | Command |
|---|---|---|---|
| 1 Draft PRD and first solution review | Why, for whom, and roughly what? | `<item>/prd.md` | `/aidlc-prd` |
| 2 Preliminary technical assessment | Can it be built, how, and about how long? | `<item>/assessment.md` | `/aidlc-assess` |
| 3 Detailed business alignment | Given that, what do we agree to build first? | `<item>/alignment.md` | `/aidlc-align` |
| 4 Final capacity and feasibility check | Do we have the people, with support and running work counted? | `planning/<round>/capacity.md` | `/aidlc-capacity` |
| 5 Internal review and planning readiness | Is each item ready to be planned? | `planning/<round>/readiness.md` | `/aidlc-planning-review` |

Owner: the Product Owner (`.claude/agents/aidlc-po-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`. All paths are in `aidlc/product/`. No step is a gate, and none replaces G1:
an item that comes out ready still becomes epics, and each epic a feature.

## Set up a round

1. **Ask for what only people know**, in one round of questions: what the round plans for (Q2 2027), the deadline of each step, who takes part
   in each, and the items with their owner and business owner. Take dates and names as given. Suggest dates only when asked, and mark
   them as suggestions.
2. **Write** `planning/<round>/round.md` from `references/round-template.md`. The project's own names for the steps and the roles go in the table;
   the five words under `Document` stay.
3. **Check** it, and show the table of items and steps it prints:

   ```bash
   python3 .claude/skills/aidlc-planning-round/scripts/planning_check.py --round <round>
   ```

## Run it

1. Run the check and read its table: every item, every step, `not started`, `draft` or `done`. The first step that is not finished is
   the one to work on; within it, the item that has least.
2. Do one step for one item, with that step's skill, and stop. Several items may be drafted in one go when the person asks for it; each still
   gets its own review.
3. **A step may start early, never finish out of order.** An architect can look at a draft PRD. But an assessment of a PRD the business owner
   has not seen, or a capacity check of an effort nobody assessed, is work done twice.
4. **When a deadline passes**, the check warns. Say which items and what is missing, and offer three ways: finish it now, take the item out of the
   round (`In round: no: <why>`), or move the date, which the owner of the round decides.

An item is done in step 1 when the PRD says `Reviewed with: <person> on <date>` or is approved, and in the others when the document says
`Status: Approved by <person> on <date>`. Both need that person's own words (R4).

## Readiness review (step 5)

1. Run `planning_check.py --round <round>` first. What it fails is fixed at its cause, or becomes a condition.
2. Propose a verdict for each item in `planning/<round>/readiness.md` (`references/readiness-template.md`):
   - **ready**: every earlier step is done and nothing outside is still only asked for.
   - **ready with conditions**: something is open, and it has an owner, a date and a way to see that it is done.
   - **not ready**: what is missing changes the scope, the effort or the date.
3. Put first what the people in the meeting have to decide: decisions still open, two items that want the same team, a dependency nobody
   agreed to. An item everybody agrees on needs one line.
4. Run the check with `--step readiness`. It refuses `ready` for an item with an unfinished step.

## Present it

Show the table of items and steps, what is late, and the one next step. For the review: the verdicts, the conditions with their owners, and the
decisions needed. Then stop: the people named in the round decide, and the status changes only on their words (R4).
Next for a ready item: `/aidlc-epics <initiative>`, then `/aidlc-roadmap`, then `/aidlc-new <initiative>/EP-n`.

## Judgment calls

- **One initiative and no fixed date:** no round is needed. Use `/aidlc-product`, and `/aidlc-assess` when the feasibility is in doubt.
- **The solution is already known** (a request with a design): step 1 is still a PRD, a short one. Review the solution with the business
  owner in the same meeting, and step 3 may then be one line (`Already aligned:`).
- **An item arrives late:** add it, and say which step it has to catch up with by when. Do not skip the assessment to save the date.
- **The project's steps are called something else** or have other people in them: change the table, not the method.
