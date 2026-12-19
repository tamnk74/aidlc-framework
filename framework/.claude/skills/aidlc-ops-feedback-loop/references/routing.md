# Routing feedback into AI-DLC

| Type | What it is | Goes to | Skill |
|---|---|---|---|
| bug | behavior contradicts an accepted criterion or the contract | defect log, regression test case | aidlc-test-execution, aidlc-test-case-design |
| enhancement | new or changed user capability | new intent -> requirements, stories | aidlc-requirements-analysis |
| nfr | slow, unavailable, insecure, inaccessible, costly | requirements change (new/tighter NFR), SLO, possibly ADR | aidlc-observability-slo, aidlc-adr-records |
| debt | internal quality or operability problem (found in incidents) | task rows | aidlc-task-breakdown |
| question | unclear usage or missing information | support answer, doc, or requirement clarification | aidlc-requirements-analysis |

Scoring defaults: reach 1-5 (1 = a handful of users, 5 = nearly all), impact 1-5 (1 = minor annoyance, 5 = blocks the core task or causes loss), confidence 0.1-1 (evidence strength), effort 1-5 (1 = hours, 5 = several weeks).
Overrides: security, data loss, and legal items are escalated regardless of score.
