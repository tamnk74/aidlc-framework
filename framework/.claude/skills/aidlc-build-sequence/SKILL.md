---
name: aidlc-build-sequence
description: Architect and Developer skill, AI-DLC Phase 2 (Ideate), between the technical breakdown and the task plan. Put the parts of a big technical change in an order where every step merges, leaves the system working, can be checked and can be undone, with the riskiest assumption tested first and one-way steps isolated, using walking skeleton, strangler, branch by abstraction, expand and contract, or parallel run. Use whenever the user asks how to roll out a large refactor or migration without a big bang, in what order to build, how to move from the old system to the new one, how to do it with no downtime, for a technical roadmap, phases or milestones, or says "we can't stop the system while we do this", even if they only ask "what goes first?".
---

# AI-DLC build sequence

A list of parts is not a plan. Built in the wrong order, a big change spends weeks on a branch that cannot merge, and the first real
test is the last day. A good order means you could stop after any step and still be content with what is running.

Owner: the Architect with the Developer. Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`. Output: the
`## Steps` table of `aidlc/specs/NNN-slug/construction/breakdown.md`.

## Inputs

`construction/breakdown.md` with its components and seams (`aidlc-technical-breakdown`), and `construction/spikes.md`: an open spike can turn the
order round, so answer the ones that block a component before you place it. Also the chosen decisions in `design-note.md`, and how the
project releases (`python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py get environments`).

If there is no breakdown and the change is in one component, you do not need one: write the components table with that single row and go on.

## Workflow

1. **Start from both ends.** Write what is running today and what is running at the end. Every step is a state between them, described as
   a system that works, not as an activity. "Refunds are written to both tables; reads still use the old one" is a state. "Work on the
   ledger" is not.
2. **See what would notice a mistake.** "Every test green" means nothing where there are no tests. If the code you are about to change has none, the first step
   pins down what it does today, wrong answers included, and changes nothing else.
3. **Choose a pattern for each part** from `references/sequence-patterns.md`: how the new thing arrives while the old one still works.
   Two patterns in one step usually means two steps.
4. **Order them:**
   1. Something new: the thinnest path through all the components, even if it does one trivial thing. Something that exists: every caller behind one
      interface, with nothing else changed. Either way the seams are proved while they are cheap to move.
   2. What would change the plan most if it went wrong.
   3. What unblocks the most other work.
   4. The rest by value to the user.
   5. One-way steps last, each on its own, after everything that could reveal a mistake.
   6. Removing the old way. It is a step with an owner. Without one, both ways stay for good and every later change is made twice.
5. **Test each step with four questions.** A "no" means split it, or move it:
   - Does it merge to the default branch with every test green, without waiting for another step?
   - If the project stopped here, would you leave the system like this?
   - Can someone see that it worked? A test, a number on a dashboard, a comparison of old and new.
   - Can it be undone in minutes, and is what was written in the meantime safe?
6. **Mark one-way steps.** Dropping a column, rewriting data in place, publishing an API others adopt, sending a message. Write the undo as
   `one-way: <why>`. It needs a backup, a rehearsal and a named person's decision (`aidlc-state-migration`), never an agent's (R4, R9).
7. **Find what can run in parallel.** Steps that need nothing from each other and share no component can go to two people or agents at once,
   once their seam is agreed. Say so under the table.
8. **Write the table** and check it:
   ```bash
   python3 .claude/skills/aidlc-technical-breakdown/scripts/breakdown_check.py --root NNN
   ```
9. **Present** the first step in detail, the rest in a line each, the one-way steps and the point where the user first gets something.
   Then stop: the order decides what is late if time runs out, so a person agrees to it. In a run (`/aidlc-run`), this belongs to the `decisions` round.

## The table

```markdown
## Steps
| Step | True when it is done | Components | Pattern | Needs | Verify | Undo |
|---|---|---|---|---|---|---|
| STEP-1 | A refund goes through ledger, provider and view for one test account | CMP-1, CMP-2, CMP-3 | walking skeleton | - | e2e test on the test account | flag `refunds.ledger` off |
| STEP-2 | Every refund is written to both places; reads use the old one | CMP-1 | expand | STEP-1 | Nightly comparison shows no difference for 3 days | Stop the second write |
| STEP-3 | Reads use the ledger | CMP-3, CMP-4 | switch reads | STEP-2 | p95 and error rate as before for 2 days | Point reads back |
| STEP-4 | The old column is gone | CMP-1 | contract | STEP-3 | No reader in code or query log for 14 days | one-way: the column's data is deleted |

Parallel: none. STEP-3 is where customers first see a difference.
```

The checker fails on: a component no step builds; an unknown `CMP-n` or `STEP-n`; a step that needs a later one; no `Verify` or `Undo`; and,
once `tasks.md` exists, a step with no task or a task that depends on a later step's task. It warns on each one-way step, on one with
ordinary steps after it, on a spike that is still open, and on a component built before one it depends on.

## Next

`aidlc-domain-api-design` for the seams that need a schema, then `aidlc-task-breakdown`: one step at a time, detailed for the first step and coarse for
the later ones, with `STEP-n` and `CMP-n` in each task's Refs. After each step is built, look at the order again. What the step taught you is
the reason it went first.
