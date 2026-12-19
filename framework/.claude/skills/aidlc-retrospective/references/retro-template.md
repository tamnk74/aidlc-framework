# Retrospective: {feature}

Status: Draft
Scope: {scope} | Date: {date} | Facilitator: <name> | Present: <names and roles>

Blameless: we ask how the process let something happen, not who did it.

## 1. Facts (from the spec folder)

{facts}

Gates that were not a plain approval:
{gates}

Change requests after Spec Freeze:
{change_requests}

Defects, and what found them:
{defects}

Postmortems:
{postmortems}

Questions still open:
{open_questions}

## 2. Where the time went

| Phase | Planned | Actual | Note |
|---|---|---|---|
| 1 Analyze | <from the plan> | <from the gate dates> | |
| 2 Ideate | | | |
| 3 Develop | | | |
| 4 Launch | | | |

Rework: <tasks redone, cases rewritten, and what caused each: a late question, a change request, a defect>

## 3. What worked (keep)

- <a practice, with the evidence that it helped>

## 4. What did not (change)

Each point names its evidence from section 1: a defect, a change request, a condition on a gate, a
skipped case, a number.

| # | Observation | Evidence | Root cause in the process |
|---|---|---|---|
| 1 | <for example: two defects were found by exploratory testing, not by a designed case> | DEF-0002, DEF-0003 | <no case covered a concurrent payment and cancel> |

## 5. Actions

Kind: framework (a skill, a rule, a checker), project (CLAUDE.md, CI, config), spec (this product's
requirements or NFRs), tooling, team. Status: proposed, agreed, done, dropped.

| ID | Action | Kind | Owner | Lands in | Status |
|---|---|---|---|---|---|
| RA-1 | <one concrete change, small enough to finish in the next cycle> | framework | <name> | <T-nnn, ADR-nnnn, CR-nnn, FB-nnn, PR or commit> | proposed |

## 6. Carried into the next cycle

- Feedback items raised: <FB-nnn in operations/feedback/feedback.csv>
- Actions from the previous retrospective and whether they held: <RA-n from NNN-slug: held / not held>
