---
title: Day to day
description: The handful of commands you use most, and the habits that keep the cycle clean.
---

| You want to | Type |
|---|---|
| See every feature and what is next | `/aidlc` |
| See one feature in detail: missing, draft, validated, stale | `/aidlc 003` |
| Do the next step, as its owning role | `/aidlc-next 003` |
| Prepare a gate | `/aidlc-gate G2 003` |
| Check the branch against the Definition of Done | `/kestrel-verify` |
| Start something new | `/aidlc-new <who wants what outcome>` |
| Fix a bug | `/aidlc-fix DEF-0004` |
| Change a frozen spec | `/aidlc-cr 003 <what changes and why>` |
| See how things are running | `/aidlc-dashboard --log ~/kestrel.log` |
| Something broke | `/aidlc-triage ~/kestrel.log <time> "<symptom>"`, see [When something breaks](/operate/incidents/) |
| Make sure a mistake never comes back | `/aidlc-learn DEF-0004` |
| Check the docs and `CLAUDE.md` are still true | `/aidlc-docs`, `/aidlc-instructions` |
| Pick what to clean up | `/aidlc-debt` |

## Habits

- **One feature per branch, one commit per feature.** `feat/NNN-slug` from main; the commit subject is
  `feat: <what the user can now do>`, with a `Task: NNN/T-003` trailer for a task.
- **Answer in your own words at a gate.** "Approved", "approved with conditions: ...", or "rejected because ...".
  Claude records exactly that, with your name.
- **Let stops be stops.** When a skill asks questions or shows a draft, it waits. That is where your judgment goes in.
- **Keep the logs.** `pnpm start --no-open 2>> ~/kestrel.log`. Curate can only learn from what was written down.
- **Review the instructions on schedule.** `/aidlc-instructions` says when the last review was; every 90 days by default.
- **Restart only what you started.** The long-running Kestrel on 7420 and the preview on 7421 are yours.
  Before trusting an error from a running Kestrel, check it was started from the current build.
