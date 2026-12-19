---
description: AI-DLC Phase 5 Curate. One page of every Curate signal - log anomalies, delivery metrics, bug escape, learn-loop recurrence, debt, and the exit checks - saved to aidlc/curate/dashboard.md
argument-hint: "[--log <file>] [--weeks 12]"
disable-model-invocation: true
---

Build the Curate dashboard: `python3 .claude/skills/aidlc-delivery-metrics/scripts/curate_dashboard.py $ARGUMENTS --write`.

Show the owner the page. Read the numbers against the baseline and the last dashboard (git history of
`aidlc/curate/dashboard.md`), not as absolutes: a rising agent share among failed deploys, an escape rate up,
a class recurring after its rule, a defect fix time pulling cycle time out. Suggest the one or two commands that
act on the worst signal. Decisions are the owner's.
