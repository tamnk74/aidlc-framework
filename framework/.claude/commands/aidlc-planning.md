---
description: AI-DLC Phase 1, product level. Run a planning round over several initiatives - draft PRD, technical assessment, business alignment, capacity check, readiness review - with who takes part, the deadline of each step, what is late and what comes next
argument-hint: "[round, e.g. 2027-q2] [<initiative> | prd|assess|align|capacity|review]"
disable-model-invocation: true
---

Planning round `$ARGUMENTS`, as the Product Owner (`.claude/agents/aidlc-po-agent.md`).

1. Find the round in `aidlc/product/planning/`: the one named, or else the open one. With none, or with a new name, set it up with the `aidlc-planning-round`
   skill: ask for the deadlines, the people of each step and the items in one round of questions, write `round.md`, check it and stop.
2. Run `python3 .claude/skills/aidlc-planning-round/scripts/planning_check.py --round <round>`. Show its table of items and steps, and what is late.
3. Pick the step: the one named, or else the first unfinished one, and in it the named initiative or the one that has least.

   | Step | Command | Writes in `aidlc/product/` |
   |---|---|---|
   | **prd** | `/aidlc-prd <initiative>` | `<initiative>/prd.md`, with business value, proposed solution, systems and timeline |
   | **assess** | `/aidlc-assess <initiative>` | `<initiative>/assessment.md` |
   | **align** | `/aidlc-align <initiative>` | `<initiative>/alignment.md`; short when the business owner agreed already |
   | **capacity** | `/aidlc-capacity <round>` | `planning/<round>/capacity.md` |
   | **review** | `/aidlc-planning-review <round>` | `planning/<round>/readiness.md` |

4. Say which step and which item comes next, and ask before starting it. Do one step for one item per turn, unless the person asked for all drafts in one go.
5. Never move a deadline, take an item out or write an approval on your own: each needs the named person's words (R4). None of this is G1.
