---
name: aidlc-technical-breakdown
description: Architect skill, AI-DLC Phase 2 (Ideate), architecture track, for work too complex to slice into tasks directly. Split a hard technical problem (a new subsystem, a re-architecture, splitting a monolith, a platform or database move, a change across several services) into components with one responsibility, one owner per piece of data and an agreed seam between each pair, read from the real code, with the unknowns named and what was deliberately not split, then check it with a script. Use whenever the user asks to break down a complex technical task, decompose a system, split a service, find module or service boundaries, divide the work between people or agents, or says "this is too big", "where do we even start" or "how do we split this up", even if they only name the big change. For ordinary stories go straight to aidlc-task-breakdown.
---

# AI-DLC technical breakdown

A story can be sliced into tasks by asking what the user sees next. A hard technical problem cannot: its difficulty is in how the
parts depend on each other. Cut it in the wrong place and every task touches every part, nobody can work alone, and the hard bit
turns up last. So this skill finds the cuts first. Tasks come later.

It is the first of four steps. Each one can also be used alone:

```
aidlc-technical-breakdown -> aidlc-spike -> aidlc-build-sequence -> aidlc-task-breakdown
what the parts are           what nobody     in which order, always   tasks of two days
and where they meet          knows yet       leaving it working       or less
```

Owner: the Architect (`.claude/agents/aidlc-architect-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`. Output: `aidlc/specs/NNN-slug/construction/breakdown.md`, format in
`references/breakdown-template.md`.

## Step 1: Does it need this?

Most work does not, and a breakdown nobody needed is one more document to keep true. It is worth it when at least one holds:

- it touches three or more components, or more than one repository or deployable
- data or traffic has to move while the system is in use
- part of it cannot be undone by `git revert`
- two or more people or agents will build it at the same time
- a task is still larger than L after slicing by story
- nobody can say how one part of it will work

If none holds, say so in one sentence and go to `aidlc-task-breakdown`. If one does, write which under `## Why it needs a breakdown`.

## Step 2: Say what is true at the end

Under `## Outcome` write two or three sentences on what the system does afterwards that it does not do now, with the FR, NFR and
US IDs. "Move to a new database" is a method, not an outcome. "Order search answers in under 200 ms at ten times today's rows
(NFR-002)" is one, and it may turn out not to need the move. If no requirement asks for the work, stop and take it to the Product
Owner: it has no reason to exist yet (R1).

## Step 3: Read how it works today

Use the knowledge hub (`aidlc/knowledge/roles/architect.md`), the project's code graph if it has one, then the code. Find:

- **Who writes each piece of data.** This matters more than who calls whom. Two writers to one table are one component, or a problem to solve first.
- **What must change together.** Look for transactions, shared types, and files that keep changing in the same commit, which the imports do not show:
  ```bash
  python3 .claude/skills/aidlc-technical-breakdown/scripts/cochange.py <folder or file> --since "12 months ago"
  ```
- **Every way in**: callers, jobs, scripts, reports, other teams. A forgotten reader is the usual reason a split fails late.

Write what you found under `## Today`, each fact with its `path:line`. A split drawn from memory puts the cut through the middle of
a transaction. For something built from nothing, write `Nothing exists yet` and the outside systems it must meet.

## Step 4: Find the cuts

Read `references/split-patterns.md` and try two different ways of cutting before you settle; the first one is usually the org chart
or the folder list. A good component:

- has **one responsibility** you can say in a sentence, in the words of the domain
- is the **only writer** of the data it owns
- can be **built and tested with its neighbours stubbed**
- **hides a decision** that could change without the others noticing

And it is not cut:

- through something that must happen all at once, or not at all, unless the seam keeps it whole. In one process it can: the called side
  works inside the caller's transaction and never commits, and the contract says so. Between processes it takes "reserve, then confirm or
  release", which is a design decision, not a line in a table
- by technical layer ("the API part", "the database part"), because no layer delivers anything alone
- when it has no data of its own and one caller: that is a function

Say in one line under `## Cuts not made` why the other way lost. Where both are reasonable and hard to reverse later, it is not yours to settle: make it a `D-n` with
`aidlc-design-decisions`, where a critic argues and a person chooses.

## Step 5: Write the components and the seams

`## Components`: one `CMP-n` row each, with what it owns, its files, the IDs it serves, what it depends on and its unknowns.
Mark a file that does not exist yet `(new)`. A forgotten reader you found in step 3 is a component too, or a file of one: no requirement asks for it, so
its Serves cell says what must go on working, `keeps: finance's morning mail`. Below the table, draw the components and seams in Mermaid.

`## Seams`: one `SEAM-n` row for every dependency, because the seam is what lets two people work at once. Each row says:

- the **contract**: the function, route, event or table, by name. If it needs a schema, `aidlc-domain-api-design` writes it.
- **what happens when the other side is slow, wrong or gone**. "It won't be" is not an answer across a process boundary.
- **how it is proved** without the other side: a contract test, a stub, a recorded sample.

If a seam needs many calls, or shares a table, the cut is in the wrong place. Move it before you write more.

`## Cuts not made`: the other way of cutting and why it lost, and what you were tempted to separate and kept together. It saves the next person from
trying again.

`## Open questions`: what only a person can answer, who that is, and what you assumed so that the work could go on (R10). A question that touches a
requirement goes to the Product Owner. Reading the code often shows that two requirements cannot both be true: that is a finding, say it first.

## Step 6: Name what nobody knows

For each component ask: could I write its tasks now, with an honest estimate? If not, the reason is an unknown. Give it an `SPK-n`
in the Unknowns column. `aidlc-spike` writes its row and answers it, before anyone estimates. A guess in an estimate looks just like knowledge.

## Step 7: Go one level down, or stop

Split a component again when it still has two reasons to change or its own unknowns hide each other. Stop when each one has one
responsibility, one owner could finish it in a few bolts, and its seams are fewer than its insides. Three to seven components is
usual. More than nine is probably two features: propose separate feature folders.

## Step 8: Check

```bash
python3 .claude/skills/aidlc-technical-breakdown/scripts/breakdown_check.py --root NNN
```

FAIL: nothing to read; two owners of the same data; a dependency cycle, or a dependency with no seam; a seam with no contract, no
failure behaviour or no proof; a file that does not exist and is not `(new)`; a component that serves no requirement and keeps nothing working, or
cites an ID that does not exist. WARN: overlapping files; a file named under Today that is in no component; a Must story or FR no component serves;
a spike not written yet; more than nine components. It also checks the steps and tasks once they exist.

A pass means the breakdown is consistent, not that the cuts are good. Only a person who knows the system can say that.

## Step 9: Present, then stop

Show the diagram, the table, the cut that lost, the one cut you are least sure of and the open questions. Ask whether the boundaries match how
the team sees the system, and wait. In a run (`/aidlc-run`), this belongs to the `decisions` round.

Next: `aidlc-spike` if there are unknowns, else `aidlc-build-sequence`. The seams then become contracts (`aidlc-domain-api-design`),
and the document is frozen with the rest at G2; after that a changed boundary is a change request (R3).
