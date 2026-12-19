# Test plan: <project / cycle>
Status: Draft | Validated on <date>
Sources: requirements <date>, architecture <date>

## 1. Scope
| Unit | Stories in scope | Out of scope (reason) |

## 2. Test levels
| Level | Proves | Components | Tool / runner | Where it runs | Owner |
| Unit | domain rules and invariants | all services | vitest | local + CI | Developer |
| API contract | each OpenAPI operation: status, schema, errors, auth | gateway, services | e2e suites | CI | Developer + QA |
| End-to-end | user journeys and acceptance criteria | web + API | Playwright / smoke scripts | local stack | QA |
| Exploratory | what scripts miss | UI | charters | local stack | QA |

## 3. NFR verification
| NFR | Method | Tool | Environment | Pass threshold | Owner |

## 4. Environments and test data
| Env | Purpose | Data source | Reset |
Rules: synthetic data only; no real personal data; seeded IDs are stable.

## 5. Automation
Automated cases live in: ... | CI job: ... | Naming: test titles carry `TC-nnn` and `US-nnn.n`.

## 6. Entry and exit criteria
**Entry (start test execution):** build deployed to the test env; smoke passes; Must tasks done.
**Exit (release readiness):**
| Criterion | Threshold | release_gate.py flag |
| Must cases passing | 100% | --min-pass-must 100 |
| All cases passing | ≥ 95% | --min-pass-all 95 |
| Open Critical defects | 0 | --max-open-critical 0 |
| Open Major defects | 0 | --max-open-major 0 |
| Every Must AC proven by a passing case | yes | (always checked) |

## 7. Severity, priority and defect workflow
| Severity | Meaning | Example in this product |
| Critical | data loss, money wrong, security hole, no workaround | charged twice |
| Major | a Must AC fails, workaround exists or not | cannot cancel an order |
| Minor | a Should AC or edge case fails; cosmetic with impact | wrong empty-state text |
| Trivial | cosmetic, no impact | 1px misalignment |
Priority is set by the Product Owner. Workflow: open → in-progress → fixed → closed | reopened; or accepted (who, why).

## 8. Test risks
| # | Risk | Likelihood | Impact | Mitigation |
