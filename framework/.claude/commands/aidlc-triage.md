---
description: AI-DLC Phase 5 Curate, incident step 1. Triage an incident read-only - logs before and after, the recent commits behind the failing routes, flags, mitigation options - for the owner to confirm and mitigate
argument-hint: "<log file> <time, e.g. 2026-12-17T10:00> \"<symptom>\""
disable-model-invocation: true
---

Triage `$ARGUMENTS` with `aidlc-incident-response`, section B.

1. Dispatch the `aidlc-triage-agent` sub-agent with the log file, the time and the symptom. It runs
   `incident_triage.py`, reads the suspect commits and handlers, and returns a hypothesis with evidence.
2. Save the draft: `incident_triage.py --log <file> --at <time> --title "<symptom>" --write`
   (`aidlc/curate/triage/`), and add the agent's hypothesis under it, marked as a hypothesis.
3. Show the owner the mitigation options, lowest risk first (flag off, revert, previous image, a read-only mode).
   **They confirm and run the mitigation**; you never restart, revert or touch the owner's instances (R9).
4. Once service is restored: `/aidlc-rca` for the root cause.
