---
name: aidlc-spike
description: Architect and Developer skill, AI-DLC Phase 2 (Ideate) and the Spike lane. Answer a technical question nobody can answer from the documents by running a small time-boxed experiment, with the question, the pass mark and what each answer changes written before it starts, the measurements kept as evidence, and the throwaway code never merged, then check it with a script. Use whenever the user asks for a spike, proof of concept, feasibility check, technical investigation or benchmark before deciding, says "can it even do that?", "will this scale?", "we don't know if", "try it and see", or when an estimate, a design option or a component rests on a guess, even if they only say "find out".
---

# AI-DLC spike

A spike buys an answer. It goes wrong in two ways: it never ends, because nobody said what would count as an answer, or it succeeds
and its code ships, because it was there. Both are settled before the first line is written.

Owner: the Architect, or the Developer who runs it. Rules R1-R12: `.claude/skills/aidlc-workflow-status/references/framework.md`.
Output: `aidlc/specs/NNN-slug/construction/spikes.md`, format in `references/spike-template.md`.

## Step 1: Is it a spike?

- The answer is in the code, the documentation or an ADR: go and read it. That is not a spike.
- The answer is a preference ("should it be a tab?"): ask the person, or use `aidlc-prototype` with real users.
- Two known options need weighing: `aidlc-design-decisions`. A spike feeds a decision with a fact, it does not make it.
- The answer can only come from trying it: a spike.

## Step 2: Write the question before the experiment

One `SPK-n` row and one `## SPK-n:` section per question. Settle these first, because after a result every number looks good enough:

- **Question**: one, answerable by yes, no or a number. "Look into the queue" is not one. "Can one queue consumer clear 500 messages
  a second with our 40 KB payload?" is.
- **Blocks**: the `D-n`, `CMP-n`, `A-n`, `RK-nn` or requirement that waits for it. If nothing waits, do not run it.
- **Pass mark**: the number or observation that means yes, taken from the NFR where there is one.
- **If yes / If no**: what the plan does in each case. If both lead to the same plan, drop the spike.
- **Method**: the smallest thing that could prove you wrong. Aim at the risky part, with real sizes and shapes of data.
- **Time box**: hours, at most 16. A bigger question is several questions.

Order spikes by how much of the plan falls over if the answer is no. Run that one first. Spikes that share nothing can run in parallel.

Show the rows and stop: the person may know an answer already, or know that a "no" is acceptable. In a run (`/aidlc-run`), they
belong to the `decisions` round.

## Step 3: Run it

- Work in a scratch folder or a worktree that will be deleted, never in the source tree. No commit from it reaches the default branch.
- Skip tests, polish and error handling, except where one of them is the question.
- Use copies and generated data. No production system, no real personal data, no live credentials (R9). If only production can
  answer, write the commands and give them to the owner.
- Keep every command and its raw output, as a block in `### Evidence`. A number with no command behind it is an opinion. The code goes away afterwards, so
  say in a line or two what the script did, or paste it if it is short.
- **Stop at the time box, answered or not.** Not knowing after a day is a finding: the part is riskier than anyone thought.

Report only what was run. If something could not be measured, write `not measured` and why. Never fill a gap with a typical value.

## Step 4: Write the answer

In the spike's section:

- `### Evidence`: the setup (versions, machine, data size), the commands, the results. Say how it differs from production.
- `### Answer`: yes, no or the number, against the pass mark, and how far it can be trusted.
- `### What it changes`: go to each thing it blocked and change it now. The `D-n` gets its options updated, the `A-n` is confirmed or
  struck, the `CMP-n` loses its unknown (take the `SPK-n` out of its cell), the estimate gets a basis. An answer that stays in this file changes nothing.

Set the status:

| Status | Means |
|---|---|
| `planned`, `running` | Not answered. What it blocks cannot be frozen at G2 |
| `answered` | Yes or no against the pass mark. A no is a success: it was cheap |
| `inconclusive` | The time box ended. `### Answer` says what happens now: a design that does not need the answer, a named person accepting the risk, or one more spike with a sharper question |
| `dropped` | No longer needed. Say why in the Result cell |

Then delete the code, or keep it on a branch named `spike/...` that is never merged. If the answer is "yes, build it", the build starts
from the spec with a failing test. Copying the spike's code in skips the review that R1 and G3 exist for.

## Step 5: Check

```bash
python3 .claude/skills/aidlc-spike/scripts/spike_check.py --root NNN
```

FAIL: nothing to read; a question that is not one; no pass mark, method or time box, or more than 16 hours; nothing blocked, or an
unknown ID; an answer with no evidence; an inconclusive spike with no way on; a decision marked `chosen` while a spike that blocks it is still open.
WARN: spikes not answered yet; evidence with no command and output; an answer that is not yes, no or a number.

## In the Spike lane

A question with no feature yet gets a feature folder of its own (`aidlc_config.py new-feature`), with `inception/intent.md` for the
question and `construction/spikes.md` for the answer. It ends there: `/aidlc`
shows it as done once every question is answered, and it has no gate, because nothing ships. A lasting answer also becomes an
ADR (`aidlc-adr-records`), so the next person finds it. To build on the answer, start the requirements in the same folder: from then on it is a feature.
