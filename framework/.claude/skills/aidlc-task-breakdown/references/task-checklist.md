# Task table format and checklist

## tasks.md format (the checker reads rows beginning with `| T-`)

```markdown
| ID | Title | Unit | Stories | NFRs | Depends | Est | Type | Refs | Status |
|---|---|---|---|---|---|---|---|---|---|
| T-001 | Set up repo, CI pipeline and environments | UOW-1 | - | NFR-004 | - | M | setup | ADR-0002 | todo |
| T-002 | Create Booking aggregate and migration | UOW-1 | US-001 | - | T-001 | M | data | domain-model | todo |
| T-003 | Implement POST /bookings with conflict check | UOW-1 | US-001 | NFR-001 | T-002 | L | backend | createBooking | todo |
| T-004 | Booking screen with error state | UOW-1 | US-001 | NFR-003 | T-003 | M | frontend | SCR-001 | todo |
| T-005 | BDD tests for US-001.1 and US-001.2 | UOW-1 | US-001 | - | T-003 | S | test | | todo |

`Status` is `todo`, `doing` or `done`. Set it to `done` in the same commit that finishes the task:
`release_gate.py` ("All tasks done") and `predeploy_check.py` count a task with no `done` as open, and the
checkout they read may not be the branch the work is on.
```

Columns ID, Title, Depends, Est are required; Unit, Stories, NFRs, Type, Refs are strongly recommended. Use `-` for none, comma-separated lists for several. Est: S, M, L (or XL to be split) or a number of hours.

## Bolt plan section
```markdown
## Bolt plan
| Bolt | Goal | Tasks | Effort |
| 1 | Walking skeleton: book a room end to end | T-001..T-005 | 3d |
```

## Checklist of often-forgotten tasks
- Walking skeleton first: smallest end-to-end path through all layers
- Test tasks from every acceptance criterion; negative paths too
- NFR verification: load test, accessibility audit, security scan, backup/restore drill
- Authentication/authorization wiring and role tests
- Data migration or seed data; environments and config; secrets handling
- Observability: logs, metrics, alerts, dashboards
- Error, empty and loading states from the screen specs
- Design tokens/design system setup for UI
- ADR follow-ups and documentation/runbook
- Spikes for unknowns, with a time-box and an expected decision
