---
description: AI-DLC Phase 5 Curate. Suggest performance improvements from evidence - per-route p95 against the baseline from the logs, the handler's Kubernetes and Google API calls - as tickets, never as unmeasured rewrites
argument-hint: "<log file> [--route /api/...]"
disable-model-invocation: true
---

Performance review for `$ARGUMENTS`.

1. `log_scan.py <file> [--route <template>]` (`aidlc-log-analysis`): the routes whose p95 rose against the
   baseline, or are slowest in absolute terms, with their request counts. No baseline: say the numbers are
   absolute and suggest `--save-baseline` on a normal day.
2. For the top one or two routes, read the handler and the module behind it: calls made one by one that could
   run together, list calls without a label or field selector, a Google API read repeated per item, work
   redone on every poll, large payloads the view does not use.
3. Each suggestion names the route, the cause at `file:line`, the expected gain and how to measure it
   (the p95 from the logs after the change). It becomes a ticket through the normal pipeline (`/aidlc-tickets`)
   only if the owner wants it. Never change code in this step.
