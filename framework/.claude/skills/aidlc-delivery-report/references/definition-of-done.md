# Definition of done (per task)

- [ ] Every acceptance criterion in the task's stories has a passing automated test tagged with its ID
- [ ] Unit, integration and relevant UI tests pass locally/CI
- [ ] Lint, type check and build pass
- [ ] Diff guard: no secrets, conflict markers, debug leftovers; TODOs carry task IDs
- [ ] Code reviewed (self-review via aidlc-code-review at minimum); Blocker/Major findings resolved
- [ ] Implementation matches openapi.yaml and domain model (or deviations documented)
- [ ] NFR tactics and verifications named in the task are in place
- [ ] Migrations, config, feature flags and docs/changelog updated
- [ ] Observability: logs/metrics added where specified; no PII in logs
- [ ] Status updated in tasks.md; follow-up tasks proposed
