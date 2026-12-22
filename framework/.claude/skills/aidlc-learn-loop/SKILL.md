---
name: aidlc-learn-loop
description: Operations and Developer skill, AI-DLC Phase 5 (Curate), closing the loop. Turn what production taught into durable machinery. A defect or post-incident finding becomes a learned review rule (LR-n) with eval fixtures, versioned and measured for recurrence. A task done by hand three times becomes a skill with an eval. A correction becomes a line in the instruction file. Checks rule fixtures and measures whether each rule stopped its defect class from coming back. Use whenever the user says turn this into a rule, make sure this never happens again, we keep making this mistake, add a review rule, make a skill for this, after a postmortem's actions are agreed, or asks whether the rules work, even if they only say "learn from this".
---

# AI-DLC learn loop

A fix stops one bug. A rule stops the class. The learn loop takes each escaped defect and each post-incident finding and asks one question: what would have caught this before it merged? The answer lands in one of four places, each with an eval, so the next agent and the next reviewer get it for free and the recurrence can be measured.

| What production taught | Where it goes | Its eval |
|---|---|---|
| A code pattern that caused a defect | a learned review rule `LR-n` in `aidlc-code-review/references/learned-rules.md` | `aidlc-code-review/evals/LR-n/bad.*` and `good.*`, checked by `rule_eval.py` |
| A behaviour the tests did not pin down | a test at the right level, named after the AC or the defect | the test itself, plus the mutation gate on the module |
| A task done by hand for the third time | a skill in `.claude/skills/<name>/` with `Learned from: PM-nnnn` | `evals/` in that skill: prompts with what a good answer must contain |
| A mistake an agent makes because the repo did not say | one line in `.claude/CLAUDE.md` under Corrections (`ALWAYS`/`NEVER`, with the date) | `instruction_check.py` (aidlc-instruction-review) keeps it true |

## 1. Classify the defect

Each defect gets a `Defect class:`, a single word or kebab-case term that is the same every time: `logging`, `validation`, `cloud-scope`, `stale-ui`, `prod-guard`. Without a class, the loop cannot count recurrence. `results_tool.py defect --class <c> [--escaped]` writes it. For an existing defect, add the line by hand.

## 2. Draft the rule

Write the rule as a row in `learned-rules.md`: the rule in one plain sentence, its class, its source (`DEF-nnnn` or `PM-nnnn`), today's date, status `proposed`, and how it is enforced.

- **pattern**: a Python regex over added lines plus "Applies to" globs (`!glob` excludes). Use it when a line of code shows the mistake. Keep the regex narrow: a rule that flags good code gets ignored.
- **review**: the reviewer judges by reading. Use it when the mistake needs context, such as "a new write endpoint not routed through the project's write guard".
- **test**: a test proves it. Name the test in the rule.

Write the fixtures for every pattern rule:

- `evals/LR-n/bad.ts`: lines the rule must catch. Take the real line from the defect, cleaned of names.
- `evals/LR-n/good.ts`: near misses it must not flag.

Then run:

```bash
python3 .claude/skills/aidlc-learn-loop/scripts/rule_eval.py --rule LR-n   # the fixtures, and where it already matches today's code
```

When the rule already matches existing code, either fix that code first (a ticket) or narrow the rule. A rule that fires on code nobody is changing is noise.

## 3. The person accepts it

Show the rule, the fixtures and the eval output. The rule becomes `active` only when the person says so (R4): set the status and add a change-log row with their name and the date. From then on:

- an `active` hit in a diff is a Blocker in `aidlc-code-review` and the reviewer agent;
- a `proposed` hit is a Major.

To retire a rule, set its status to `retired` and add a change-log line. Never delete the row or reuse its ID: the history is the version.

## 4. Skills from repeated work

A task done by hand three times, such as the same triage, the same migration or the same release step, is a skill candidate. Draft it with `anthropic-skills:skill-creator` or by hand in `.claude/skills/aidlc-<name>/`:

- put a `Learned from: PM-nnnn` (or the tickets) line in the body;
- add an `evals/` folder: two or three realistic prompts, each with what a good answer must contain and must not do;
- keep scripts standard-library Python and read-only unless writing is the skill's point.

`learn_metrics.py` warns about a learned skill without evals, and `aidlc_doctor.py` checks that every name it cites exists.

## 5. Measure

```bash
python3 .claude/skills/aidlc-learn-loop/scripts/learn_metrics.py --out aidlc/curate/learn-metrics.md
```

For each rule, it counts that class's defects per 30 days before and after the rule, and how many escaped. It warns in these cases:

- an active rule's class recurred: sharpen the rule, or the defect needs a test, not a pattern;
- a class has two or more defects and no rule: a candidate;
- defects have no class.

Read it at every Curate review (`/aidlc-curate-check`). It informs; it does not gate.

## Model behaviour

The guide also asks you to monitor model behaviour when the product uses AI. If the product calls no AI model there is nothing to monitor in the product; the AI that matters then is the one writing it. Its behaviour is measured through three signals:

- the **AI involvement** section of each post-incident review;
- the share of agent-authored commits behind defects (`delivery_metrics.py`);
- the framework audit (`aidlc-audit`).

## Rules

- Never weaken a rule or a fixture to make a diff pass (R8). Change the code, or retire the rule with a reason the person accepts.
- Fixtures contain no real cluster names, project IDs, tokens or Secret values.
- One rule per lesson. Combining classes hides which one works.
