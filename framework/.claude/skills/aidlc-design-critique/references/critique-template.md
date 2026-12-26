# Template: design/critique.md

```markdown
# Design critique: <NNN-slug>
Status: Draft
Critic: aidlc-design-critic-agent (screens), <date> | Dropped: <n> findings whose evidence did not hold

## Journeys walked
| Journey | Persona | Finished? | Where it got hard |
|---|---|---|---|
| Find and cancel an order | Support agent | yes, 6 steps | the list does not say which orders can be cancelled (DC-2) |

## Seen
| Screen | State | Width | Seen as |
|---|---|---|---|
| SCR-001 | default | 390 | design/critique/SCR-001-default-390.png |
| SCR-002 | error | 1440 | html only |

## Findings
| ID | Screens | Principle | What the person meets | Evidence | Basis | Severity | Fix | Decision |
|---|---|---|---|---|---|---|---|---|
| DC-1 | SCR-001 | C6 | Cancel takes effect at once; a wrong row cannot be undone | SCR-001 has no confirm or undo state | measured | blocker | undo for 10 seconds, in the row | fixed |
| DC-2 | SCR-001, SCR-002 | C2 | The order number is louder than its status, which is what they came for | SCR-001-default-390.png | seen | major | status first, number quiet | accepted: number is read aloud on calls (Minh) |

## Keep
- <what works, and must survive the fixes>
```

- Finished?: `yes`, `partly`, `no`, `not seen`.
- Principle: `C1` to `C10`. Basis: `measured`, `seen`, `opinion`. Severity: `blocker`, `major`, `minor`.
- Decision: `open`, `fix`, `fixed`, `accepted: <reason> (<name>)`, `rejected: <reason> (<name>)`.
- No findings is a valid result: keep the table's header and write `None.` below it.
