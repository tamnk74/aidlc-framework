---
name: aidlc-epic-breakdown
description: Product Owner skill, AI-DLC Phase 1 (Analyze), product level. Break a PRD, a big feature or any complex request into epics (EP-n) and user stories (EP-n.m), each epic one outcome a user would notice with a done-when, its dependencies and what it leaves out, each story small, in "As a, I want, so that" form with a priority, a size and how it would be shown, covering every Must capability and split by user outcome rather than by technical layer, checked by a script; each epic then becomes one feature folder. Use whenever the user asks to break down, split or slice something big, for epics, user stories or a story map from a PRD or idea, a product backlog, "this is too big, where do we start", "turn this into tickets for the PO board", even if they only say "break this down". For the stories and Given/When/Then criteria of one feature that already has a folder, use aidlc-requirements-analysis; for developer tasks from a finished design, use aidlc-task-breakdown.
---

# AI-DLC epic breakdown (Phase 1: Analyze, product level)

Something big becomes manageable when each piece can be finished, shown and used without the others. Split it by parts of the
system instead, and nothing works until everything does. This skill finds the pieces that stand alone.

| Level | ID | Size | Lives in |
|---|---|---|---|
| Capability | `CAP-n` | What the product can do | `prd.md` |
| **Epic** | `EP-n` | One outcome, 2 to 8 stories, becomes one feature folder | `epics.md` (this skill) |
| **User story** | `EP-n.m` | One thing a user can do, a day or a few | `epics.md` as one line, then `US-nnn` with criteria in the feature |
| Unit of work | `UOW-n` | Stories of one feature built and shipped together | the feature's `units-of-work.md` |
| Task | `T-nnn` | Hours | the feature's `tasks.md` |

Owner: the Product Owner (`.claude/agents/aidlc-po-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `prd.md`, or a complex request in the person's own words. **Output:** `aidlc/product/<initiative>/epics.md`, in the format of
`references/epics-template.md`.

## Steps

1. **Read the input.** With a PRD, check its status: if it is a draft, say so and ask whether to go on. Without one, restate the request
   in two sentences, and ask up to four questions whose answers would change the split (who uses it, what must work first,
   what is fixed, what already exists), each with a suggested default. With "use defaults", go on and write each default under
   `## Assumptions` (R10). A request with fewer than about three stories needs no epics: say so and point to `/aidlc-new` or `/aidlc-fast`.

2. **Walk the user's path.** Under `## The path`, write what each persona does from start to finish, in five to ten steps. Epics are usually stretches of that
   path. Starting from the path rather than from the capability list shows the steps nobody wrote down, such as "what
   happens when the payment fails".

3. **Cut the epics.** Each has one outcome in the user's words, a `Done when` that anyone could check, its dependencies and what
   it leaves out. Read `references/split-patterns.md` when a piece is too big or a split feels forced. Two tests:
   - Finish this epic and stop the project. Is somebody better off? If not, it is a layer, not an epic.
   - Does its name say what a user can do? "Payment service" does not. "Pay without an account" does.

4. **Write the stories.** Two to eight for each epic: `As a <persona>, I want <capability> so that <outcome>`, with a priority, a
   size and `Shown by`. Include the unhappy ones: refused, empty, undone, not allowed. Split every `L`. Priority is within the epic, so a Must epic can hold Could stories.

   Write no Given/When/Then criteria here. They are written in the feature, just before it is built, when more is known.
   Two copies would soon disagree.

5. **Order them.** The epics that make up the PRD's first release come first; say which they are. Among those, put first the epic that
   tests the riskiest assumption or gives something usable from start to end, not the one that is easiest. Write the reason under `## Order`. Remove a dependency where you can: circular ones mean the cut is in
   the wrong place. The list is numbered and holds every epic.

6. **Check**, and fix every FAIL at its cause:

   ```bash
   python3 .claude/skills/aidlc-product-requirements/scripts/product_check.py --root <initiative> --only epics
   ```

   With a PRD it proves that every Must capability has an epic. It cannot tell whether the epics add up to the product: read the path
   from step 2 against them once more. A step no story covers becomes a story, or an open question with an owner.

## Present it

Show one table: epic, outcome, number of stories, depends on, priority. Then the suggested first epic and why, what you
left out, and the split you were least sure of with the alternative. Ask what is wrong, missing or too big. When the Product Owner
approves in their own words, set `Status: Approved by <name> on <date>` (R4).

Next: `/aidlc-roadmap` when there is a choice of what comes first, or straight to the first epic with `/aidlc-new <initiative>/EP-n`.

## When an epic becomes a feature

`/aidlc-new <initiative>/EP-n` creates the folder. Then:

- `intent.md` says `From: <initiative>/EP-n` and starts from the epic's outcome, its `Done when` and the objectives it serves.
- The epic's `**Feature:**` field names the folder. This is bookkeeping: an approved file stays approved. Any other change to it goes back to
  `Status: Draft`.
- Each story line becomes one or more `US-nnn` with criteria. `**Traces to:**` cites it with its initiative (`FR-002, shop-checkout/EP-1.2`). A story
  that is dropped is named in the feature's `Out of scope` with the reason.
- The epic's `Done when` becomes a criterion of a Must story.
- An assumption or open question the feature rests on is cited (`shop-checkout/A-2`), not copied under a new number.
- `product_check.py` finds a story the feature never picked up, and a citation that leads nowhere.
- From then on the feature's folder is the truth for its stories. `epics.md` keeps the outline and is not kept in step
  line by line. After G2, a change is a change request (R3).

## Judgment calls

- **The person wants tickets in a tracker:** write `epics.md` first and check it, then copy it across with its IDs if a connector is available
  and they asked for that. The file stays the source.
- **An existing backlog of loose items:** group them by the outcome they serve. Items that serve none are the finding; list them for
  the Product Owner to drop or explain.
- **Sizes are guesses** until the feature is designed. Say so if someone adds them up into a date.
