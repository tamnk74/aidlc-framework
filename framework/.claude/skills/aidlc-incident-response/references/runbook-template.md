# Runbook: <alert or failure mode>
Owner: <team> | Last reviewed: <date> | Alert: <name> | SLO protected: <name>

## Symptoms and confirmation
What the alert says; how to confirm it is real (dashboard link, query).

## Impact and severity
Who is affected and how. Sev1 if <...>; Sev2 if <...>.

## Diagnosis (read-only unless marked CHANGES STATE)
1. Check <dashboard>: look for <pattern>.
2. Query: `<log or metric query>` expecting <normal> vs <abnormal>.
3. Recent changes: last deploy/flag/config change in the past 2 hours?

## Mitigation (safest first)
1. Roll back the last release: <procedure> (CHANGES STATE; approver: incident commander)
2. Turn off feature flag <name>.
3. Scale / restart <component> (CHANGES STATE).
4. Fail over to <...> (CHANGES STATE; data risk: <...>).

## Escalation
If not mitigated in 30 minutes, escalate to <role/contact>. Vendor support: <link>.

## Verification
SLI back within SLO for 15 minutes; error rate < <x>; smoke test passes.

## Follow-ups
Create task rows for permanent fixes; update this runbook.
