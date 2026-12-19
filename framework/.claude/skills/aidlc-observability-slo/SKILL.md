---
name: aidlc-observability-slo
description: Operations skill, AI-DLC Phase 4 (Launch) and Phase 5 (Curate). Turn AI-DLC non-functional requirements into SLIs, SLOs and error budgets, and design the observability plan with metrics, logs, traces, dashboards and symptom-based alerts (including burn-rate alert thresholds), each alert linked to a runbook. Use whenever the user asks for monitoring, SLO or SLI definition, error budget, alerting strategy, dashboards, logging standards, observability plan, or "how will we know it's working in production", even if they only say "set up monitoring".
---

# AI-DLC observability and SLOs

Operations feedback is only as good as what you can see. AI-DLC already holds measurable NFRs (availability, latency, throughput) and a business success metric from the intent; this skill turns them into things production can measure and alert on. The aim is few, meaningful signals: alerts that mean a user is hurting, each with a runbook, rather than a wall of noise that on-call learns to ignore.

## Inputs

`aidlc/specs/NNN-slug/inception/requirements.md` (NFRs, success metric from the intent), `aidlc/specs/NNN-slug/construction/architecture.md` (components, dependencies, failure modes, observability section), ADRs, OpenAPI operations, and `aidlc/specs/NNN-slug/operations/deployment-plan.md` (rollout watch items). If NFRs lack numbers, list the missing targets as questions and propose defaults marked as assumptions.

## Stage 1: Clarify briefly

Ask only what is open: monitoring stack (Prometheus/Grafana, Datadog, CloudWatch, others), who is on call and when, alert channels, tolerance for pages versus tickets, data retention, and user-facing critical journeys. Offer defaults and wait.

## Stage 2: Define SLIs and SLOs

For each critical user journey or operation (from stories and the API) define:
- **SLI**: a ratio of good events to valid events, e.g. successful requests / all requests, requests under 2 s / all requests, jobs finished on time / jobs scheduled, data fresher than 5 min / reads.
- **SLO**: a target and window traced to an NFR ("99.9% over 30 days" from NFR-001). Don't set SLOs tighter than the NFR or the architecture can support; say what the target costs.
- **Error budget**: compute with the script:
  ```bash
  python3 .claude/skills/aidlc-observability-slo/scripts/slo_calc.py --slo 99.9 --window-days 30 --metric http_requests_total --prometheus
  ```
  It prints the budget in minutes and requests, the multi-window burn-rate alert table (fast burn pages, slow burn tickets), and optional Prometheus-style rule text to adapt to the real metric names and labels.
- **Error budget policy**: what the team does when the budget is spent (freeze feature releases, prioritize reliability tasks), agreed with the product owner.

## Stage 3: Write the observability plan

Write `aidlc/specs/NNN-slug/operations/observability.md` with `references/observability-template.md`:
1. SLO table (journey, SLI, SLO, window, NFR, owner) and error budget policy
2. **Metrics** per component: the golden signals (latency, traffic, errors, saturation) plus business KPIs tied to the success metric
3. **Logs**: structured JSON, severity levels, correlation/trace IDs on every request, no secrets or personal data, retention
4. **Traces**: spans for each external call and database access, sampling approach
5. **Dashboards**: service overview (SLOs first), per unit of work, dependency health, business KPI
6. **Alert catalogue**: alert, condition, severity, who is notified, runbook link, SLO or NFR protected. Page only on symptoms users feel (burn-rate, outage); cause-level signals (CPU, queue depth) go to tickets or dashboards unless they predict imminent user impact. Every page-level alert needs a runbook (create them with aidlc-incident-response) and a named owner.
7. Rollout watch items from the deployment plan

Keep it tool-agnostic unless the user named a stack; then give concrete rule/dashboard definitions for that stack and say they are untested drafts until applied in the real system.

## Finish

Report SLOs defined, alerts proposed (pages versus tickets), gaps (an NFR you could not make measurable), and next step: runbooks for each page-level alert.
