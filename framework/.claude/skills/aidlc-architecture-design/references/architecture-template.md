# Architecture: <project>
Status: Draft | Validated on <date>
Sources: requirements <date>, design brief <date>

## 1. Drivers
Top functional capabilities | Constraints | Quality scenarios
| ID | Quality | Scenario (source, stimulus, response, measure) | From NFR |

## 2. Context (C4 L1)
```mermaid
graph LR
  U[Employee] --> S[System]
  S --> E[Microsoft Entra ID]
  S --> M[Mail/Calendar API]
```

## 3. Containers (C4 L2)
```mermaid
graph TB
  W[Web app] --> A[API]
  A --> D[(Database)]
  A --> Q[[Queue]]
```
Technology per container and why.

## 4. Unit-to-component mapping
| Unit | Components built | Depends on |

## 5. Key decisions
| ADR | Decision | Alternatives | Reason |

## 6. NFR traceability
| NFR | Tactic | Component | Verification |

## 7. Data
Stores, ownership, sensitive data, retention, backup.

## 8. Integration and API style
## 9. Security
## 10. Deployment and environments
## 11. Observability and operations
## 12. Failure modes and recovery
## 13. Assumptions, risks, open questions
| # | Item | Impact | Mitigation/Owner |
