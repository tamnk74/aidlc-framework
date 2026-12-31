# round.md template

Path: `aidlc/product/planning/<round>/round.md`, for example `planning/2027-q2/`. Keep the headings, the column names and the five words in
`Document`: `planning_check.py` reads them. The names of the steps, the people and the dates are the project's own.

```markdown
# Planning round: <round>
Status: Draft
Owner: <who runs the round>
Plans for: <Q2 2027>

## Steps
| Step | What | Document | Who | Deadline |
|---|---|---|---|---|
| 1 | Draft PRD and first solution review | prd | <Product Owner, business owner> | <YYYY-MM-DD> |
| 2 | Preliminary technical assessment | assessment | <Product Owner, architect> | <YYYY-MM-DD> |
| 3 | Detailed business alignment | alignment | <Product Owner, business owner> | <YYYY-MM-DD> |
| 4 | Final capacity and feasibility check | capacity | <Product Owner, delivery manager, architect> | <YYYY-MM-DD> |
| 5 | Internal review and planning readiness | readiness | <Product Owner, delivery manager> | <YYYY-MM-DD> |

## Items
| Item | Owner | Business owner | In round |
|---|---|---|---|
| <initiative folder> | <Product Owner> | <who speaks for the business> | yes |

## Notes
- <what was decided about the round itself, by whom>
```

- **Item** is a folder name in `aidlc/product/`. It may not exist yet: `/aidlc-prd <item>` creates it.
- **In round** is `yes`, or `no: <why>`. Do not delete an item that leaves the round: the reason is worth keeping.
- **Deadline** is the last day the step may finish. When a date moves, change it here and say who moved it under `## Notes`.
