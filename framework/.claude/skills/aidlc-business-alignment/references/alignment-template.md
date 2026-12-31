# alignment.md template

Path: `aidlc/product/<initiative>/alignment.md`. Keep the headings and the column names: `planning_check.py` reads them.

```markdown
# Business alignment: <initiative>
Status: Draft
Owner: <Product Owner>

## Solution
<The option of assessment.md that was agreed, in the business owner's terms, and what they gave up by choosing it.>

## Scope
| Capability | In | Why |
|---|---|---|
| CAP-1 | <MVP, later or out> | <the reason> |

## Business rules
| Rule | Decided by |
|---|---|
| <a rule the product must follow, with its number or its exception> | <person> |

## Constraints and alternatives
<Each technical constraint the business owner was shown, what it costs them, and what they chose.>

## Priority and timeline
<Where it stands among the other items, the go-live both sides expect, and what moves it.>

## Quarterly deliverables
| Quarter | Deliverable | Covers | Shown by |
|---|---|---|---|
| <Q2 2027> | <what somebody can use at the end of it> | CAP-1 | <how anyone can see it is there> |

## Decisions still open
| Decision | Owner | Needed by | If nobody decides |
|---|---|---|---|
| <question, with its OQ-n> | <person> | <YYYY-MM-DD> | <the default> |
```

**Already aligned earlier?** Then the file is four lines, and the step is done:

```markdown
# Business alignment: <initiative>
Status: Approved by <business owner> on <YYYY-MM-DD>
Owner: <Product Owner>
Already aligned: <the meeting or message where it was agreed, and what was agreed>
```
