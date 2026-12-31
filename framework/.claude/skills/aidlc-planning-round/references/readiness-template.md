# readiness.md template

Path: `aidlc/product/planning/<round>/readiness.md`. Keep the headings and the column names: `planning_check.py` reads them.

```markdown
# Planning readiness: <round>
Status: Draft

## Verdicts
| Item | Verdict | Why |
|---|---|---|
| <initiative> | <ready, ready with conditions, or not ready> | <the fact that decides it> |

## Conditions
| Item | Condition | Owner | Due |
|---|---|---|---|
| <initiative> | <what has to be true, so that anyone can see whether it is> | <person> | <YYYY-MM-DD> |

## Decisions needed
- <the decision, who makes it, by when, and what happens if nobody does>

## Not in the plan
- <item>: <why, and when it is looked at again>
```

- **ready**: every step before this one is done. The checker reads the documents and refuses the word otherwise.
- **ready with conditions**: work can be planned, and each condition has an owner and a date. An unfinished step is a condition.
- **not ready**: say what is missing and which step brings it.
- With no condition, keep the heading and write "None".
