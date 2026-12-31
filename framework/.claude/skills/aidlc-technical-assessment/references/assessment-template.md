# assessment.md template

Path: `aidlc/product/<initiative>/assessment.md`. Keep the headings, the column names and the seven rows of the summary: `planning_check.py`
reads them. Assumptions and open questions go in `prd.md` (`A-n`, `OQ-n`), so an initiative has one list of each; cite them here.

```markdown
# Technical assessment: <initiative>
Status: Draft
Owner: <architect>
From: prd.md

## Summary
| Item | Preliminary assessment |
|---|---|
| Technical feasibility | <feasible, feasible with ..., not feasible, or unknown until ...> |
| Complexity | <Low, Medium or High> |
| Estimated development | <about 4 months> |
| Dependency | <the systems and teams it waits for, or "nothing outside the team"> |
| Earliest start | <2027-02> |
| Expected go-live | <Q2 2027> |
| Key constraint | <the one thing that decides the date> |

## Architecture outline
<Which existing parts change, what is new, where the data lives, in five to ten lines. Cite the page or the code you read.>

## Options
| Option | How it works | Good at | Costs | Effort | Recommended |
|---|---|---|---|---|---|
| A | <one line> | <what it gives> | <what it costs or risks> | <total> | yes |
| B | <one line> | <what it gives> | <what it costs or risks> | <total> | no |

## Dependencies
| System or API | What we need | Owner | State | Ready by |
|---|---|---|---|---|
| <system> | <the change or the access> | <person or team> | <ready, agreed, asked or unknown> | <2027-03> |

## Estimate
Unit: <person-weeks>
| Part | Low | Likely | High | Based on |
|---|---|---|---|---|
| <part of the recommended option> | <n> | <n> | <n> | <a past change like it, the code read, or "a guess: ..."> |

## Constraints
- <limit of a system, a rule of the project, a release calendar>

## What would change this
- <the answer or the spike that could move the estimate most>
```

- **Estimated development** is time on the calendar; the estimate table is effort. Say both: four people for one month is not four months.
- **Dependencies** with none: keep the table's heading and write one line saying so.
