# Observability plan: <project>
Status: Draft | Validated on <date>

## 1. SLOs
| Journey/operation | SLI (good/valid events) | SLO | Window | From NFR | Owner |
| Book a room (POST /bookings) | non-5xx responses / all | 99.9% | 30 days | NFR-001 | Team A |
| Search | requests < 2 s / all | 95% | 30 days | NFR-002 | Team A |
Error budget policy: when the budget is exhausted, freeze feature releases; reliability tasks first until recovered.

## 2. Metrics
| Component | Traffic | Errors | Latency | Saturation | Business KPI |

## 3. Logs
Format: JSON. Required fields: timestamp, level, service, trace_id, request_id, user_id (hashed), message. No secrets or personal data. Retention: ...

## 4. Traces
Spans: inbound request, each DB query, each external call. Sampling: ...

## 5. Dashboards
Service overview (SLOs, burn rate), unit dashboards, dependencies, business KPIs.

## 6. Alert catalogue
| Alert | Condition | Severity (page/ticket) | Notify | Runbook | Protects |
| BookingsFastBurn | burn rate 14.4x over 1h and 5m | page | on-call | runbooks/bookings-errors.md | SLO Book a room |
| QueueDepthHigh | depth > N for 15 min | ticket | team | runbooks/queue-backlog.md | NFR-003 |

## 7. Rollout watch items
(from deployment plan)

## 8. Gaps and assumptions
