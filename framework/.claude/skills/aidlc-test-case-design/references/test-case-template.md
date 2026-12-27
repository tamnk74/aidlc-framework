# Test cases: <project / unit>
Status: Draft | Validated on <date>
Sources: user-stories <date>, test-plan <date>, openapi <unit> <date>

## Questions for the Product Owner
| # | AC | Why it can't be tested as written | Proposed wording |

## Cases
The checker reads rows that start with `| TC-`. Keep one table; use `<br>` for multi-line steps.

| ID | Covers | Title | Level | Type | Priority | Auto | Preconditions | Steps | Expected |
|---|---|---|---|---|---|---|---|---|---|
| TC-001 | US-001.1 | Signed-in user sees last 20 orders newest first | e2e | positive | Must | frontend e2e: orders.spec.ts | user with 25 orders | 1. Sign in<br>2. Open Orders | 20 rows; first row is the newest order date |
| TC-002 | US-001.2 | New user sees the create-first-order prompt | e2e | negative | Must | manual | user with 0 orders | 1. Sign in<br>2. Open Orders | "No orders yet" text and a Create order button |
| TC-003 | US-001.1 | Orders API rejects a missing token | API | security | Must | services/api-gateway test/e2e | none | GET /api/orders without Authorization | 401, error body matches the error model |
| TC-004 | NFR-002 | Orders list p95 under 500 ms at 50 rps | perf | performance | Should | k6 script | seeded 10k orders | run 5 min at 50 rps | p95 < 500 ms, errors < 1% |

## Often missed
One row per situation of `often-missed.md` (aidlc-test-case-design): the cases that cover it, or `none:` and the reason.

| Situation | Cases or reason |
|---|---|
| Leaving in the middle | TC-005 |
| Cancel and repeat | |
| Focus and keys | |
| There and back | none: nothing is dragged or undone |
| Small and narrow | |
| What the screen promises | |
| A part that is not there | |
| Saved data from elsewhere | |
| More than expected | |
| An assistant that acts | none: no assistant |

## Coverage
Paste the summary from tc_check.py here after each change.
