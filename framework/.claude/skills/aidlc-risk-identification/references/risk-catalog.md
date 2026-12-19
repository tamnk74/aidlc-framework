# Risk categories and the register format

## Categories

| Category | Ask of these requirements, on this stack |
|---|---|
| `technical` | Which requirement is hard or unproven on our stack: a library or API version that may not support it, a volume or latency target we have never measured, a concurrency or consistency problem, a browser limit? |
| `dependency` | What do we need that we do not control: an external API (quota, auth scope, versioning, deprecation), a permission, another team's change, another feature landing first? |
| `blocker` | What stops design or build until someone acts: an open decision, a missing answer, missing access? Who can unblock it? |
| `security` | What could expose data or allow an action someone should not take: secrets, tokens, wider scopes, a new trust boundary, an injection path, abuse by a legitimate user? |
| `compliance` | Which duty applies to the data this touches (its classification, retention, audit logging, consent), and what if we miss it? |
| `operational` | What breaks in use: a long-running operation, a migration of settings or state files, rollback, support, observability, a regression in existing behaviour? |
| `schedule` | Deadline, budget, the size of the work against the time, scope creep. |
| `people` | Knowledge held by one person, a skill the team lacks, an approver who is not available at the gate. |

Evidence from Curate counts most: an incident (`PM-nnnn`), an escaped defect (`DEF-nnnn`) or a
monitoring finding (`FB-nnn`) in the same area sets the likelihood from what happened, not from a guess.

## Register (requirements.md, section "9. Risks")

```markdown
## 9. Risks
| ID | Risk | Category | Likelihood | Impact | Mitigation | Owner | Status | Rests on |
|---|---|---|---|---|---|---|---|---|
| RK-01 | The PDB API could differ across the cluster versions users run, because the client library targets 1.29+ | technical | medium | high | Spike in Ideate against the oldest supported version; integration test against a disposable cluster | Architect | open | NFR-002, package.json |
| RK-02 | Design could stall because nobody has decided whether DaemonSet pods count | blocker | high | medium | PO decides OQ-2 before G1 | Tam (PO) | open | CON-1 |
```

Likelihood and impact: `low`, `medium`, `high` (scored 1, 2, 3; rank = likelihood × impact).
Status: `open`, `mitigated`, `accepted (<name>, <date>)`, `closed`. Owner: a role or a person.
The `Category` and `Rests on` columns are optional for older features; new registers use them.
