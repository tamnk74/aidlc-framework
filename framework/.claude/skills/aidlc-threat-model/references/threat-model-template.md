# Threat model: <feature title>

Status: Draft
Feature: <NNN-slug> | Architect: <name> | Date: <YYYY-MM-DD>
Sources: requirements.md (NFR-xxx), architecture.md section 9, <unit>/openapi.yaml, ADR-xxxx

## 1. Scope

What this model covers (the components and flows the feature adds or changes) and what it leaves to
the system as it is today.

## 2. Assets

| Asset | Why it matters | Classification | Where it lives |
|---|---|---|---|
| <for example: payment amount> | <money safety invariant> | <from system/glossary.md> | <service, table> |

## 3. Data flow and trust boundaries

```mermaid
flowchart LR
  user([Customer browser])
  subgraph edge [Public edge]
    gw[api-gateway]
  end
  subgraph internal [Internal network]
    svc[service]
    db[(database)]
  end
  user -- "HTTPS, JWT" --> gw
  gw -- "user id header" --> svc
  svc --> db
```

| # | Boundary | Crossed by | Trust assumed on the far side |
|---|---|---|---|
| B1 | browser → public edge | every request | none: validate everything |

## 4. Threats

STRIDE: S spoofing, T tampering, R repudiation, I information disclosure, D denial of service,
E elevation of privilege. Status: open, mitigated, accepted, transferred.

| ID | Threat | STRIDE | Component | Risk | Mitigation | Verified by | Owner | Status |
|---|---|---|---|---|---|---|---|---|
| TM-001 | <User B sends user A's order id to the cancel endpoint and cancels A's order> | E | orders | High | Owner check in the update's WHERE clause; another user's order returns 404 (NFR-003) | TC-031, TC-032 | - | mitigated |
| TM-002 | <...> | T | api-gateway | Medium | <control, with the NFR, ADR or contract rule> | T-014 | - | open |

Categories not applicable to this feature, with the reason: <for example "R: no new action that needs an audit trail">.

## 5. Risk notes

One line per High or Medium row: why that likelihood and that impact.

## 6. Accepted by design

Shortcuts the project accepts on purpose (for example local-only settings), and where the production
answer is described. These are not threats to fix in this feature.

## 7. Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
