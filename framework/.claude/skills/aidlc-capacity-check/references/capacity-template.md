# capacity.md template

Path: `aidlc/product/planning/<round>/capacity.md`, one for the whole round: teams are shared, so items cannot be checked one by one. Keep
the headings and the column names: `planning_check.py` reads them and does the sums again.

```markdown
# Capacity check: <round>
Status: Draft
Unit: person-weeks

## Capacity
| Team | Quarter | People | Weeks | Time off | Ongoing work | Support and BAU | Available |
|---|---|---|---|---|---|---|---|
| <team> | <Q2 2027> | <n> | <n> | <n> | <n> | <n> | <n> |

## Demand
| Item | Team | Quarter | Effort | Confirmed by |
|---|---|---|---|---|
| <initiative> | <team> | <Q2 2027> | <n> | <who in that team said so> |

## Dependencies
| Item | Needs | From | State | Ready by |
|---|---|---|---|---|
| <initiative> | <what, from outside the teams above> | <person or team> | <ready, agreed, asked or unknown> | <2027-03> |

## Milestones
| Item | Quarter | Milestone |
|---|---|---|
| <initiative> | <Q2 2027> | <what is delivered by the end of it> |

## Roadmap
| Order | Item | Decision | Start | Go-live | Why |
|---|---|---|---|---|---|
| 1 | <initiative> | <in, later or drop> | <2027-02> | <Q2 2027> | <the reason, for later, drop or a changed effort> |
```

- **Available** = People x Weeks - Time off - Ongoing work - Support and BAU. All in the `Unit:`.
- **Support and BAU** is what the team really spent on production support and daily work in recent quarters, not what it hopes to spend. It is never 0.
- **Demand** has one row for each team and quarter an item needs, also for teams outside your own.
- An item that is `later` or `drop` keeps its row with the reason, and its demand is not counted.
