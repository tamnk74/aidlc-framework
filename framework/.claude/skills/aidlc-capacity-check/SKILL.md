---
name: aidlc-capacity-check
description: Product Owner skill with the delivery manager and the architects, AI-DLC Phase 1 (Analyze), product level. Check whether the teams can really deliver the initiatives of a planning round - people and weeks per team and quarter, less time off, ongoing work and a support and BAU buffer, against the refined effort each item needs from each team, plus other teams' commitments, outside dependencies, quarterly milestones and a proposed delivery roadmap - with the sums done again by a script that fails an overbooked team. Use whenever the user asks for capacity planning, resource or team availability, "do we have enough people", workload against BAU or production support, whether next quarter's plan is realistic, a refined estimate before commitment, or a proposed delivery roadmap from estimates, even if they only say "can the team take this on". For ranking epics by value use aidlc-roadmap-priorities, and for forecasts from measured throughput aidlc-delivery-metrics.
---

# AI-DLC capacity check (Phase 1: Analyze, product level)

Every item looked possible alone. This step adds them up. The plan that fails is the one that counts people twice, or counts support as free time, so both are
written down and the sums are done by a script.

Owner: the Product Owner (`.claude/agents/aidlc-po-agent.md`), with the delivery manager for people and the architects for effort. Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** the round's `round.md`, each item's `assessment.md` and `alignment.md`, `aidlc/product/roadmap.md` when there is one.
**Output:** `aidlc/product/planning/<round>/capacity.md`, in the format of `references/capacity-template.md`.

## Steps

1. **Ask the delivery manager for the numbers of each team and quarter**: people, weeks, time off, work already promised, and the time support and
   daily work took in recent quarters. Take measured numbers where they exist (tickets, time records, `aidlc-delivery-metrics`). Never fill
   in a number yourself: a team with no numbers is a question with an owner.

2. **Refine the effort** with the architects: only the scope that was agreed as MVP, split by team and quarter. Someone from each team says yes to its number
   (`Confirmed by`). A refined effort far from the assessment's gets its reason in the roadmap.

3. **Include the other teams.** A change needed from a team outside the round is either a row in Demand, when its people can be
   counted, or a row in Dependencies, with who agreed and by when.

4. **Add it up and run the check.** It works out what is available, sums the demand per team and quarter, and fails a team that is over:

   ```bash
   python3 .claude/skills/aidlc-planning-round/scripts/planning_check.py --round <round> --step capacity
   ```

5. **When it does not fit**, offer what a person can choose: a smaller MVP, a later start, an item left for later, help from another team with who
   agrees to it. Say what each does to the milestones. Do not lower the support buffer or the effort until it fits: those are measurements, not choices.

6. **Propose the roadmap**: each item `in`, `later` or `drop`, with a start, a go-live and its milestone per quarter. Follow the order of `roadmap.md` or
   the priority agreed with the business; where capacity forces another order, say so in `Why`.

## Present it

Show for each team and quarter what is available and what is wanted, what does not fit and the options, the dependencies nobody has agreed to, and the proposed roadmap.
Then stop: people decide what is in. `Status: Approved by <person> on <date>` only on their words (R4).
Next: `/aidlc-planning-review <round>`.

## Judgment calls

- **It fits exactly:** then it does not fit. Say how little slack is left, and what would be cut first.
- **One person is needed by two items:** count that person as a team of one. Averages hide it.
- **Nobody knows the support load:** take the last quarter's tickets or on-call records. If there are none, agree a figure with the delivery manager
  and write that it is a guess.
- **People who will be hired** are not capacity until they have started, and not fully for the first months.
