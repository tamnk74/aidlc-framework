---
title: When something breaks
description: An incident from the first symptom to the rule that stops it coming back - triage, mitigate, root cause, fix, review, learn.
---

An incident is something you notice in the running product. Examples:

- a page or endpoint that errors;
- a route that got slow;
- a change that did something it should not have;
- a leaked credential.

The order below is the guide's, and the order never changes: **restore service first, understand it second**.

## Before it happens

Keep the application's logs in a file, so there is evidence to read:

```sh
<start command> 2>> ~/app.log          # or export your platform's logs to a file
```

The log scan reads the field names in the optional `[logs]` table of `aidlc/config.toml`; without it, it says so.

On a normal day, save a baseline. Anomalies are measured against it, not as raw counts:

```sh
python3 .claude/skills/aidlc-log-analysis/scripts/log_scan.py ~/app.log --since 24h --save-baseline
```

## The eight steps

| # | Step | Type | Who acts |
|---|---|---|---|
| 1 | **Triage, read-only.** The triage agent compares the logs before and after, ranks the recent commits behind the failing routes (ticket, risk tier, agent or person) and lists the mitigations. The draft goes to `aidlc/curate/triage/`. | `/aidlc-triage ~/app.log 2026-12-17T10:00 "checkout returns 500"` | The agent |
| 2 | **Mitigate.** Choose the lowest-risk option: flag off; `git revert <sha>` and redeploy; the previous release; or a safer mode if the project has one. | (you run it) | You |
| 3 | **Root cause.** The agent traces the cause to a line, a commit and the check that missed it. You accept or reject it. Only your words write `Root cause accepted by:`. | `/aidlc-rca` | The agent traces, you decide |
| 4 | **Fix**, through the normal pipeline: a failing regression test first, review at its tier, then Launch. An emergency changes how fast the review happens, not whether it happens. | `/aidlc-fix DEF-nnnn` | As any change |
| 5 | **Post-incident review**, with the AI checklist: which agent, which model, what review missed, what a person verified. Actions are typed (rule, skill, instruction, eval, doc, backlog...). | `/aidlc-pir` | You and the agent |
| 6 | **Learn.** A finding becomes a learned review rule `LR-n` with bad and good fixtures; it stays proposed until you accept it. A task done by hand three times becomes a skill with evals. | `/aidlc-learn PM-0001`, `/aidlc-skillify` | You accept |
| 7 | **Docs.** Update the runbook entry for the symptom, and the README if behaviour changed. You check the diff. A lesson for every agent becomes a line in the instruction file. | `/aidlc-docs`, `/aidlc-instructions review` | You check |
| 8 | **Backlog.** What is bigger than the fix goes to `docs/aidlc/improvement-backlog.md` with its evidence, and back to Analyze. | `/aidlc-new <item>` | You rank |

A **security incident**, such as a leaked credential or an unintended write to production data, also takes the security lane: a threat row (`TM-nnn`), a security test case, and no details in public text until it is fixed. See [Spike and security fix](/aidlc-framework/lanes/spike-and-security/).

## What the AI never does

- Run the mitigation, restart or redeploy anything, revert on the default branch, or merge (R9).
- Write your acceptance of a root cause, a rule's `active` status, or an instruction-review row (R4).
- Copy log values into a record: resource names, paths, messages, tokens, secret values. Route templates, error codes and source frames are enough.
- Weaken a test or a rule to make the fix pass (R8).

## Did it work?

`/aidlc-learn metrics` counts each defect class before and after its rule. `/aidlc-metrics` shows:

- **bug escape rate**;
- **defect fix time**, the slow tail of cycle time;
- **agent share** of deploys and of failed deploys.

Read them at the Curate review (`/aidlc-dashboard`).
