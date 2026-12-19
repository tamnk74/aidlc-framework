---
description: AI-DLC Phase 4 Launch and Phase 5 Curate. Delivery metrics from git and the records - deployment frequency, change failure rate, mutation score, cycle time ticket to production
argument-hint: "[weeks]"
disable-model-invocation: true
---

Delivery metrics for the last `$ARGUMENTS` weeks (default 12), with the `aidlc-delivery-metrics` skill.

1. `delivery_metrics.py --weeks <n>`. Read-only.
2. Report the table, then the trend: deploys per week; failure rate against frequency; the mutation score per
   critical module; the cycle-time tail. Say plainly what is "not measured yet" and why; do not estimate it.
3. Name at most three bottlenecks with their evidence, and propose each as an improvement-backlog line with an owner.
   Add them only when the owner agrees.
