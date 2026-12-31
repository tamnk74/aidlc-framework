---
name: aidlc-technical-assessment
description: Architect skill with the Product Owner, AI-DLC Phase 1 (Analyze), product level. Make a preliminary technical assessment of one initiative from its PRD, before anything is promised - is it feasible, how complex, two or three ways to build it with one recommended, the architecture in outline, the systems and APIs it depends on with an owner and a state, limits, a rough effort estimate as low, likely and high with what each number rests on, the earliest start and the expected go-live - with a one-table summary for the business, checked by a script. Use whenever the user asks for a technical or feasibility assessment, a rough estimate, T-shirt size or ballpark of an initiative or PRD, "can we build this and how long would it take", dependencies or constraints before planning, or solution options for the business, even if they only say "check this with the architect". For one decision inside a feature use aidlc-design-decisions, for a question that needs an experiment aidlc-spike, for the full design of a feature aidlc-architecture-design, and for tasks aidlc-task-breakdown.
---

# AI-DLC technical assessment (Phase 1: Analyze, product level)

The business needs an answer in days, and the honest answer is a range. This skill gives a range that can be defended: every number says what it
rests on, and the one thing that decides the date is named. It is not a design. The design comes in Ideate, feature by feature.

Owner: the Architect (`.claude/agents/aidlc-architect-agent.md`), with the Product Owner for what the PRD means. Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `aidlc/product/<initiative>/prd.md`, the knowledge hub, the code of the systems it touches.
**Output:** `aidlc/product/<initiative>/assessment.md`, in the format of `references/assessment-template.md`.

## Steps

1. **Read the PRD for what drives the cost**: the Must capabilities, the systems it names, data classes, volumes. If two readings of a capability
   differ much in effort, ask the Product Owner before estimating; otherwise write the reading you took as an assumption in `prd.md`.

2. **Look at what exists.** Ask `aidlc-knowledge-hub`, then read the code or the contract of each system the solution touches. Write down what you read. A system you
   could not read is `unknown`, and its part of the estimate is a guess and says so.

3. **Sketch two or three options** that really differ: in where the change goes, in what is bought, in what is left out. Include the smallest one that
   meets the Musts. Recommend one, with what it costs.

4. **List the dependencies**: each system, API, team or vendor, what you need from it, who can say yes, and the state:
   `ready` (it works today), `agreed` (that person said by when), `asked`, or `unknown`. Only what a person told you is `agreed`.

5. **Estimate the recommended option** in parts, low, likely and high. Take past work of the same kind before opinion. A part with a high above
   three times its low is not understood: split it, or propose a spike (`aidlc-spike`) and say what the answer would change.

6. **Turn effort into dates last.** Earliest start follows from the dependencies and who is free; go-live from the start, the likely effort and
   the people. Real capacity is checked in `aidlc-capacity-check`, so say that these dates are before that check.

7. **Fill in the summary**, seven rows a business owner can read alone, and run the check:

   ```bash
   python3 .claude/skills/aidlc-planning-round/scripts/planning_check.py --item <initiative> --step assessment
   ```

## Present it

Show the summary table, the recommended option against the next best, and what could move the date most. Then stop. The Architect sets `Status: Approved by
<name> on <date>` in their own words (R4). Next: `/aidlc-align <initiative>`.

## Judgment calls

- **Not feasible as asked** is a result. Say what is, and what it would leave out.
- **Pressed for one number:** give the likely one with its range. If only one number may be written down, write the high one and say so.
- **The date came first** ("it must be live in June"): estimate without it, then show what fits before June. Never shrink the estimate to fit.
- **Everything depends on one unknown:** a spike of a day or two is worth more than a finer table.
- **AI writes the code:** estimate from recent measured work (`aidlc-delivery-metrics`), not from a factor. Reviews, other teams and
  releases do not go faster.
