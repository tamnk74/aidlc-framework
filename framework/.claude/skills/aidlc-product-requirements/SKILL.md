---
name: aidlc-product-requirements
description: Product Owner skill, AI-DLC Phase 1 (Analyze), product level. Write the PRD, the product requirements document for a new product or an initiative that spans several features, with the problem and who has it, objectives with a baseline and a target number, capabilities that each serve an objective and cite evidence, the smallest first release, what is out of scope, constraints, assumptions with their cheapest test, and open questions, checked by a script. Asks a short round of questions first. Use whenever the user asks for a PRD, product requirements document, product spec, product brief, product vision, one-pager for a new product, MVP scope, product goals or success metrics, "write up this product idea", "what should the first version have", even if they only say "write a PRD". For the sign-off document of one feature folder (NNN-slug), use aidlc-requirements-brief.
---

# AI-DLC product requirements document (Phase 1: Analyze, product level)

The PRD says **why and what** for something bigger than one feature. It sits above the feature folders:

| Document | Covers | Says | Approved |
|---|---|---|---|
| `prd.md` (this skill) | A product or an initiative | Problem, objectives, capabilities, first release | By the Product Owner. It opens no gate |
| `requirements.md` and the Requirements Brief | One feature | Testable FR and NFR, stories with Given/When/Then | At G1 |

Keep the detail out. A PRD that lists every field and error message is out of date before the second epic starts, and
nobody reads it. That detail belongs to the feature, written when it is about to be built.

Owner: the Product Owner (`.claude/agents/aidlc-po-agent.md`). Rules R1-R12:
`.claude/skills/aidlc-workflow-status/references/framework.md`.

**Input:** `market-research.md` when it exists (if it proposes `no-go` or `learn more` and nobody has decided to go on, say so before you start), what the person says, and what the product already does (the README and the
knowledge hub, through `aidlc-knowledge-hub`). **Output:** `aidlc/product/<initiative>/prd.md`, in the format of
`references/prd-template.md`.

**Is a PRD needed?** One capability that people already asked for is a feature: say so and point to `/aidlc-new <intent>`.
A PRD earns its place when there are several features, several kinds of user, or a real question of whether to do it at all.

## Steps

1. **Read before asking.** The market research, the README, the open rows of `docs/aidlc/improvement-backlog.md`. Do not ask what they answer.

2. **One round of questions**, at most eight, each with two to four options and a suggested default. Ask first what would
   change the shape of the product:
   - Who has the problem, and what do they do about it today?
   - What will be different in numbers, and what is that number now?
   - What must the first release prove? What may it leave out?
   - What is fixed: deadline, budget, law, a system it must work with?
   - Who can say no?

   Stop and wait. With "use defaults" or "just write it", go on and write each default as an assumption `A-n` (R10).

3. **Problem and users.** Describe the problem without the solution. If a sentence only makes sense once the product
   exists ("users lack a dashboard"), ask what they cannot do today, and write that. Each persona has a situation, not a
   biography, and evidence.

4. **Objectives.** One to three. Each is a change in what users or the business do, with a baseline, a target number and a date.
   "Launch the app" is an output, not an objective. No baseline yet: write `unknown, measure first`, and plan
   to measure it before the first release changes anything. A target nobody gave you is your proposal: say so in an assumption.

5. **Capabilities.** Five to twelve, as things a user can do ("pay without an account"), not as parts ("a guest checkout
   service"). `Must`: the objectives cannot be met without it. `Should`: they would be met later or less well. `Could`: nobody would miss it at first.
   Each serves an objective and cites evidence. One that serves no objective is out of scope, whoever asked for it. If everything is a
   Must, ask which one they would ship without.

6. **First release.** The smallest set that can move one objective, or prove the riskiest assumption. It need not hold every Must: those are needed in
   the end, not on the first day. Say what you will learn from
   it and what result would make you stop. Then **out of scope**, each with its reason: this section saves the most arguments later.

7. **Assumptions and open questions.** Look for the four that sink products: will people want it, can they use it,
   can we build it, does it pay or is it allowed? Each assumption has the cheapest test you can think of, which is rarely "build it".

8. **In a planning round** (`aidlc-planning-round`), also fill in the sections marked for it in the template: business value, the proposed solution with the user
   journey, systems and integrations, the timeline. The solution is a proposal to react to, in the user's words; the technical assessment tests it.
   Show the draft to the business owner early and write `Reviewed with: <person> on <date>` when they have seen it. Outside a round, delete these sections.

9. **Check**, and fix every FAIL at its cause:

   ```bash
   python3 .claude/skills/aidlc-product-requirements/scripts/product_check.py --root <initiative> --only prd
   ```

   Never invent a baseline, a target or a piece of evidence to make it pass. Ask, or say it is an assumption.

## Present it

Give the path and six lines: the problem, the objectives with their numbers, the first release, the biggest thing left out, the
riskiest assumption with its test, and the questions still open. Ask what is wrong or missing. When the Product Owner approves in
their own words, set `Status: Approved by <name> on <date>` (R4). Next: `/aidlc-epics <initiative>`, or `/aidlc-assess <initiative>` in a planning round.

An approved PRD is not G1. Each feature still has its own requirements, and its own approval.

## Judgment calls

- **The person arrives with a solution** ("an app with a chatbot"): write the need behind it as the problem, and the
  solution as a constraint only if someone imposed it.
- **Changing an approved PRD:** edit it, set it back to `Status: Draft`, and list which epics and started features cite what changed. A
  feature that passed G2 changes through `aidlc-change-request` (R3), not through the PRD.
- **Another shape is wanted** (slides, an email, a one-pager): same facts and IDs, written next to the PRD, never instead of it.
