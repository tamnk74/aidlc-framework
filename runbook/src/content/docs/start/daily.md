---
title: Day to day
description: The handful of commands you use most, and the habits that keep the cycle clean.
---

| You want to | Type |
|---|---|
| See every feature and what is next | `/aidlc` |
| See one feature in detail: missing, draft, validated, stale | `/aidlc 003` |
| Go to the next gate, answering one round of questions at a time | `/aidlc-run 003` |
| Do only the next step, as its owning role | `/aidlc-next 003` |
| Prepare a gate | `/aidlc-gate G2 003` |
| See every gate still open on one page | `/aidlc-gate all 003` |
| Check a ticket against its Phase 3 checks and the G3 pack | `/aidlc-develop-check 003 T-001` |
| Make one small, low-risk change | `/aidlc-fast <what you want>` |
| Start something new | `/aidlc-new <who wants what outcome>` |
| Fix a bug | `/aidlc-fix DEF-0004` |
| Change a frozen spec | `/aidlc-cr 003 <what changes and why>` |
| See how things are running | `/aidlc-dashboard --log ~/app.log` |
| Something broke | `/aidlc-triage ~/app.log <time> "<symptom>"`, see [When something breaks](/aidlc-framework/operate/incidents/) |
| Make sure a mistake never comes back | `/aidlc-learn DEF-0004` |
| Check the docs and `CLAUDE.md` are still true | `/aidlc-docs`, `/aidlc-instructions` |
| Pick what to clean up | `/aidlc-debt` |

## Habits

- **One feature per branch, one commit per feature.** `feat/NNN-slug` from main; the commit subject is
  `feat: <what the user can now do>`, with a `Task: NNN/T-003` trailer for a task.
- **Answer in your own words at a gate.** "Approved", "approved with conditions: ...", or "rejected because ...".
  Claude records exactly that, with your name.
- **Let stops be stops.** When a skill asks questions or shows a draft, it waits. That is where your judgment goes in.
- **Keep the logs.** Send your application's stderr to a file (`<start command> 2>> ~/app.log`). Curate can only learn from what was written down.
- **Review the instructions on schedule.** `/aidlc-instructions` says when the last review was; every 90 days by default.
- **Restart only what you started.** A long-running instance or a preview that someone else started is theirs.
  Before trusting an error from a running instance, check it was started from the current build.
