# Artifact templates

## intent.md

```markdown
# Intent: <feature title>
Status: Draft
From: <initiative>/EP-n, or who asked and when

## Intent
<2-4 sentences: who wants what outcome, and why now. For an epic, its outcome and its `Done when`.>

## Success metric
<The objective it serves (<initiative>/OBJ-1), or: metric, baseline, target, by when>

## Stakeholders
| Who | What they want from this |

## Scope
**In:** ...  **Out:** ...

## Constraints
<as stated, with who said so>
```

## requirements.md

```markdown
# Requirements: <project name>
Status: Draft | Validated on <date>

## 1. Business intent
<2-4 sentences: outcome, who benefits, success metric>

## 2. Scope
**In scope:** ...
**Out of scope:** ...

## 3. Personas
| Persona | Description | Primary goals |

## 4. Functional requirements
| ID | Requirement | Priority | Source |
| FR-001 | The system shall ... | Must | intent; Q3; EX-002, EX-007 |

## 5. Non-functional requirements
| ID | Category | Requirement (measurable) | Applies to |
| NFR-001 | Performance | 95% of searches return in under 2 s at 200 concurrent users | All units |

## 6. Constraints
<stack, deadline, budget, compliance mandated by the user>

## 7. Assumptions
| ID | Assumption | Why (question it defaulted) | Risk if wrong | Owner | Validated |
| A-1 | ... | Q4 (defaulted) | ... | Tam (PO) | no |

## 8. Open questions
| ID | Question | Owner | Blocks |
| OQ-1 | ... | Tam (PO) | FR-003 |

## 9. Risks
| ID | Risk | Category | Likelihood | Impact | Mitigation | Owner | Status | Rests on |
| RK-01 | ... | technical | medium | high | ... | Architect | open | NFR-002 |
```

## user-stories.md

```markdown
# User stories

## US-001: <short title>
**As a** <persona>, **I want** <capability> **so that** <outcome>.
**Priority:** Must | **Size:** M | **Traces to:** FR-001, FR-004, NFR-002 (and `<initiative>/EP-n.m` when the feature came from an epic)

**Acceptance criteria**
1. Given <context>, when <action>, then <observable result>.
2. Given <error context>, when <action>, then <handled behavior>.

**Notes:** <edge cases, open questions>
```

Story quality check (Independent, Negotiable, Valuable, Estimable, Small, Testable): split any story that has "and" joining two separate outcomes or more than five criteria.

## units-of-work.md

````markdown
# Units of work

## UOW-1: <name>  (build order: 1)
**Purpose:** <one sentence>
**Stories:** US-001, US-002, US-005
**Depends on:** none | UOW-x
**Applicable NFRs:** NFR-001, NFR-004
**Definition of done:** <observable, testable>
**Estimated bolts:** 1-3

## Dependency view
```mermaid
graph LR
  UOW-1 --> UOW-2
  UOW-1 --> UOW-3
```

## Traceability matrix
| FR/NFR | Stories | Unit |
Gaps found: <none | list>
````

## questions.md

```markdown
# Clarification log
## Round 1
| # | Question | Options offered | Answer | Date |
```