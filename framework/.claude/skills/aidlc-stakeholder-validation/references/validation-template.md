# validation.md template

```markdown
# Stakeholder validation
Status: Draft

## Human review
| Date | Reviewer | Confirmed | Struck | Corrected | Added (source) |
|---|---|---|---|---|---|
| 2026-12-16 | Tam (PO) | FR-001..FR-004, A-1 | FR-005 (EX-012 implicit, unsupported) | NFR-001: 2 s at 250 pods | SRC-06 (review notes) |

## Read-backs
| Stakeholder | Sent / presented | Items | Reply | Date |
|---|---|---|---|---|
| Tam (owner) | presented in session | FR-001..FR-004, CON-1, OQ-2 | confirmed; refined FR-003 (SRC-07) | 2026-12-16 |
| Platform team | sent by Tam, message | FR-006, A-2 | pending | |

## Decisions
| ID | Conflict or question | Options | Decision | Decided by | Date | Why |
|---|---|---|---|---|---|---|
| DEC-1 | CON-1: include DaemonSet pods? | A include (EX-005); B exclude (EX-009) | B: exclude, and say so in the view | Tam (PO) | 2026-12-16 | they are never evicted by a drain |
```

Read-back reply: `pending`, `confirmed`, `confirmed with changes (<what>, <source>)`, `rejected (<why>)`.
A decision row is written only when the named person has decided (R4). After it, set the contradiction's
status to `decided (DEC-n)` and cite `DEC-n` as the source of the requirement it changes.
