# prd.md template

Path: `aidlc/product/<initiative>/prd.md`. Keep the `##` headings and the column names: `product_check.py` reads them.
Replace every `<...>`. A section with nothing to say keeps its heading and one line saying why. `A-n` and `OQ-n` numbers run
on across the initiative's files: if `market-research.md` has A-1 to A-3, start at A-4.

```markdown
# PRD: <product or initiative>
Status: Draft
Owner: <Product Owner>

## Problem
<Three to five sentences: who has the problem, when it happens, how often, what it costs them, what they do today. Cite the evidence.>

## Users
| Persona | Situation | What they need | Evidence |
|---|---|---|---|
| Shop owner | <when and where they meet the problem> | <the outcome> | MF-2 |

## Objectives
| ID | Outcome | Metric | Baseline | Target | By when |
|---|---|---|---|---|---|
| OBJ-1 | More buyers finish paying | paid orders / started checkouts | 31% (SRC-05) | 45% | 2027-06 |

## Capabilities
| ID | Capability | For | Serves | Priority | Evidence |
|---|---|---|---|---|---|
| CAP-1 | Pay without creating an account | Buyer | OBJ-1 | Must | MF-3, SRC-05 |

## First release
<The smallest set of capabilities that can move an objective: CAP-1, CAP-3. What we will learn from it, and what would make us stop.>

## Out of scope
- <thing>: <why, and whether later or never>

## Constraints
- **Data:** <what personal, payment or secret data it touches, and its classification>
- **Compliance and project rules:** <duties; the project's Forbidden and Mandated rules it comes near>
- **Deadline and budget:** <as stated, by whom, or "none stated">
- **Technology:** <only what someone imposed, with who>

## Assumptions
| ID | Assumption | Risk if wrong | Cheapest test | Owner |
|---|---|---|---|---|
| A-4 | <what has to be true for this to work> | <what falls over> | <smallest way to find out> | <person> |

## Open questions
| ID | Question | Owner | Blocks |
|---|---|---|---|
| OQ-1 | <question> | <person> | CAP-2 |
```

**Only when there is no `market-research.md`:** add a `## Sources` section with that document's table, so evidence can be cited:

```markdown
## Sources
| ID | Source | Kind | Published | Read | Link |
|---|---|---|---|---|---|
| SRC-01 | Support tickets tagged checkout, Q4 | internal | 2026-12 | 2026-12-20 | <where they are> |
```

**Evidence** may be `MF-n`, `SRC-nn` or `A-n` from this initiative, or an ID from a feature or from Curate written with its
feature number (`003/FB-002`, `001/DEF-0004`).
