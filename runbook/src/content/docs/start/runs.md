---
title: Run to the next gate
description: How /aidlc-run does every step up to G1 or G2 and asks you once, not after each step.
---

`/aidlc-next` does one step and stops. `/aidlc-run 003` does every step up to the next gate and stops only for a **round**: one message
with everything it needs from you.

| To | Stops | What you settle |
|---|---|---|
| G1 | `questions` | What the intent leaves open |
| G1 | `review` | The draft: strike what is wrong, decide contradictions, accept risks by name |
| G2 | `decisions` | Every design decision, whether there is a UI, and the questions of the design and test steps |

A one-story feature (`/aidlc-run 003 small`) skips the first round: it drafts from your intent and shows its assumptions at the review. For a small, low-risk
change, use the [fast lane](/aidlc-framework/lanes/small-change/) instead.

## Answer a round

Answer by number: "1 a, 2 c, D-1 B because ...". "Use defaults" accepts the suggested details. Design choices, contradictions and
risks need your own answer. Then type `/aidlc-run 003` again if Claude does not go on by itself.

## What to look at

- **Assumptions (`A-n`).** Where a run had no answer it took the safest default and wrote it down. The final report lists them all.
- **Everything is a draft** until you approve the gate. You still type `/aidlc-gate G1 003`: a run never records an approval.

It stops outside a round for restricted data, a Forbidden or Mandated rule, a change to what G1 signed, a check that fails after
two repairs, a prototype your users must try, or anything outside the repository.

## Long runs

The files are the memory. Use `/clear` between rounds to keep the context small, then type `/aidlc-run 003` again: it goes on where it
was. `aidlc_metrics.py` shows how many rounds each feature took and how long they waited.

## When to go step by step

Use `/aidlc-next` or a named step when the feature is new ground and you want to steer each part. Develop and Launch have no run: a
person approves each plan, each review and each release ring.
