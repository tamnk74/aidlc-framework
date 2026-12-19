---
description: AI-DLC Phase 2 Ideate. API and data contract for a unit (domain model, openapi.yaml with the project's safety, error and scope fields), checked before any code exists
argument-hint: "<NNN> [UOW-n]"
disable-model-invocation: true
---

Draft the contract for `$ARGUMENTS`, as the Architect (`.claude/agents/aidlc-architect-agent.md`).

1. Take the unit named, or else the first unit with no `construction/<unit>/openapi.yaml`. The design note's
   decisions the unit depends on should be `chosen`; name any that are not.
2. Run `aidlc-domain-api-design` for the unit (domain model, data model, `api.md`, `openapi.yaml`) with the
   project's contract rules (its CLAUDE.md and profile): every operation carries its kind, request schema,
   response type, error codes, safety behaviour and one request and response example.
3. Run `openapi_check.py` (and the project's contract check, if its profile or config provides one) on the unit's
   contract. Fix every FAIL. A new write to an external system, or a write that the project's rules forbid, is not
   drafted: stop and ask the person.
4. Present the operations table (method, path, kind, guard, production, story) for a human review. That review is
   part of G2; no implementation starts before it. Next: `/aidlc-spec <NNN> <UOW-n>`, and QA's test cases.
