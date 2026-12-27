# Implementation rules

**Follow the sources of truth in this order**: accepted ADRs and architecture, then the unit's domain model and OpenAPI contract, then the story's acceptance criteria and screen spec, then repo conventions, then your own preferences. If two of the first four disagree, stop and report.

**Contract fidelity**
- Paths, methods, status codes, field names, types and error shapes match openapi.yaml exactly. If the contract is wrong, propose a contract change; don't diverge.
- Domain invariants live in the domain layer (aggregate methods), not scattered in controllers or UI.
- Persist only what the data model lists; migrations match the model.

**Security and data**
- Validate input at the boundary; enforce authorization per operation role; no secrets in code or logs; mask PII in logs; parameterized queries.

**Errors and edge cases**
- Every negative-path acceptance criterion has an implemented, tested behavior with the specified message or code.

**NFRs**
- Implement the tactic the architecture names (cache, index, timeout, retry with backoff, rate limit) and add the verification the task lists.

**UI**
- Consume design tokens, not raw values; implement every state in the screen spec (loading, empty, error); keep focus order, labels, and contrast as designed.

**Code quality**
- Small functions, clear names, no dead code or commented-out blocks, no TODO without a task ID (`TODO(T-012)`).
- Match the surrounding style; run the formatter and linter the repo uses.

**Commits** (only when asked): small, reversible, message in the form `type(scope): summary` ending with the trailers `Task: NNN/T-003` and the model. One task per commit: the checks find a ticket's change by its trailer.
