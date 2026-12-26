# Review checklist

**Behavior vs criteria**
- [ ] Each AC in scope has implemented behavior and a tagged test
- [ ] Negative-path criteria implemented with specified messages/codes
- [ ] No behavior beyond the task's scope

**Contract and model**
- [ ] Routes, verbs, status codes, request/response schemas match openapi.yaml
- [ ] Error model used consistently
- [ ] Aggregates enforce invariants; no business rules in controllers/UI
- [ ] Migrations match the data model; reversible where policy requires

**Architecture and ADRs**
- [ ] Layer/module boundaries respected; no forbidden dependencies
- [ ] Only approved libraries/patterns; new dependency justified
- [ ] Config via environment, not hard-coded

**NFRs**
- [ ] Performance: no N+1 queries, pagination on lists, indexes for new queries, timeouts on external calls
- [ ] Reliability: retries with backoff and idempotency where specified
- [ ] Observability: structured logs, metrics/trace points, no PII or secrets logged
- [ ] Accessibility (UI): `ui_check.py` clean on the change; keyboard, widths and zoom tried in the running app, or marked not measured

**Security**
- [ ] Input validated at the boundary; output encoded
- [ ] Authorization checked per operation and per resource owner
- [ ] Parameterized queries; no string-built SQL/commands
- [ ] Secrets only from the secret store; errors don't leak internals

**Quality**
- [ ] Clear names, small functions, no dead code or commented-out code
- [ ] TODOs reference task IDs
- [ ] Tests deterministic, meaningful, not over-mocked
- [ ] Docs/OpenAPI/changelog updated where behavior changed
