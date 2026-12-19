---
description: AI-DLC Phase 5 Curate. Run the loop after a release - signals, incidents, root cause, post-incident review, rules and skills, instruction and doc upkeep, debt - and end with backlog items that re-enter Analyze
argument-hint: "[<NNN>] [signals|incident|learn|upkeep|review]"
disable-model-invocation: true
---

Phase 5 Curate for `$ARGUMENTS`, as Operations with the Product Owner. Where there is no hosted service, the
signals are the owner's own instance logs, the defects they report, and the repo's history.

Run the part named, or walk them in this order, one per turn:

1. **signals**: `/aidlc-dashboard [--log <file>]`; `/aidlc-logs` for detail. Read against the baseline.
2. **incident** (when something broke): `/aidlc-triage` (agent triages read-only) → the owner confirms and
   mitigates → `/aidlc-rca` (agent traces, owner accepts or rejects) → the fix through the normal pipeline
   (bug-fix lane) → `/aidlc-pir` (AI checklist).
3. **learn**: `/aidlc-learn <DEF|PM>` for rules with eval fixtures, `/aidlc-skillify` for repeated work,
   `/aidlc-learn metrics` for recurrence.
4. **upkeep**: `/aidlc-instructions` (scheduled, and after any `instruction` action), `/aidlc-docs` (runbook
   and README, checked by the owner), `/aidlc-debt`, `/aidlc-perf` when a route is slow.
5. **review**: `aidlc-retrospective` with `delivery_metrics.py` and `learn_metrics.py`; the owner re-ranks
   `docs/aidlc/improvement-backlog.md` and each item carries its evidence. Fold architecture changes into the
   knowledge hub (`kb_build.py build`). `/aidlc-curate-check` for the exit criteria.

End with the next intent from the top of the backlog, and tell the owner to type `/aidlc-new <intent>`:
the loop goes back to Analyze.
