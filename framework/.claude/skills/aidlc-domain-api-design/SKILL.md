---
name: aidlc-domain-api-design
description: Architect skill, AI-DLC Phase 2 (Ideate), architecture track. Produce the detailed design for one AI-DLC unit of work, including domain model (DDD aggregates, entities, value objects, events, state machines), data model with ER diagram, and API contracts as an OpenAPI skeleton with every operation traced to a user story. Use whenever the user asks for domain modeling, data model, ER diagram, schema design, API design, OpenAPI or REST contract, event design, or low-level design for a unit of work or feature, after the architecture is chosen, even if they only say "design the backend for this unit".
---

# AI-DLC domain and API design (per unit)

Architecture decides the big shapes; this skill designs one unit inside them. Doing it per unit keeps the design small enough for the team to validate (mob construction) and lets units be built independently. Traceability to stories is the thread: each model element and each API operation exists because a story needs it.

## Inputs

`aidlc/specs/NNN-slug/inception/` (stories and acceptance criteria for the unit, NFRs), `aidlc/specs/NNN-slug/construction/architecture.md` (style, stores, API conventions, security), and `aidlc/specs/NNN-slug/design/screens/` when UI specs exist (each screen's data needs and states define queries, commands and error cases). Default to the first unit in build order; ask if the unit is unclear.

## Stage 1: Clarify domain gaps (short)

Read the unit's stories and list what the domain model needs but the documents don't say: business rules and invariants, lifecycle and statuses, ownership and permissions, uniqueness and ID formats, deletion vs archiving, concurrency and idempotency, data retention and PII. Ask only the questions that change the model, numbered with options and defaults, and stop for answers. If the unit is straightforward CRUD, say so and proceed with stated assumptions.

In a run (`/aidlc-run`), these questions belong to the `decisions` round (framework section 3, Runs).

## Stage 2: Domain model

Write `aidlc/specs/NNN-slug/construction/<unit>/domain-model.md`:

1. **Ubiquitous language**: glossary of domain terms as the business uses them
2. **Bounded context and aggregates**: aggregate roots, entities, value objects, and the invariant each aggregate protects; keep aggregates small and reference others by ID
3. **Domain events** and commands that change state, with the story each serves
4. **State machines** (Mermaid `stateDiagram-v2`) for anything with a lifecycle
5. **Data model**: Mermaid `erDiagram` plus a field table (type, null, constraints, index, PII flag, retention)
6. **Rules and edge cases** taken from the acceptance criteria (negative paths become explicit rules)

## Stage 3: API contract

Write `aidlc/specs/NNN-slug/construction/<unit>/api.md` (operations table: method/path or message, purpose, auth/role, story, screens that call it) and `aidlc/specs/NNN-slug/construction/<unit>/openapi.yaml` following `references/api-conventions.md`. Rules:

- Every operation declares `x-story: US-xxx` (list for several) and a unique `operationId`
- Define the shared error model once; each operation lists its realistic error responses (validation, not found, conflict, forbidden)
- Pagination, filtering, idempotency keys for unsafe retries, and versioning per the architecture's conventions
- Security scheme from the architecture; roles per operation
- For asynchronous designs describe events/messages (name, payload schema, producer, consumers, ordering and delivery guarantees) in `api.md`

Check the contract: `python3 .claude/skills/aidlc-domain-api-design/scripts/openapi_check.py aidlc/specs/NNN-slug/construction/<unit>/openapi.yaml --stories aidlc/specs/NNN-slug/inception/user-stories.md` reports operations without `x-story`, duplicate operationIds, missing error responses, and Must stories with no operation.

A story that needs no API (a metrics story, a docs or build story) or a unit with no API and no unit design
(an ops or docs unit) gets a one-line note, so the trace shows n/a instead of a gap:
`- US-012: no API (per-RPC metrics are read in Prometheus)` or `- UOW-5: no API and no unit design (docs and manifests)`.
Write it in `construction/architecture.md` before Spec Freeze, or in `construction/trace-notes.md` after it
(the note changes no contract, so the validated documents stay untouched). For gRPC, an `rpc` carries its
story in a `// US-nnn` comment above it or in the RPC table of `api.md`.

## Finish

Present the model and contract for validation, noting assumptions and open questions. Don't generate implementation code. The contract is part of the spec frozen at Gate G2; after that, changes need a change request (framework R3). Suggest next: aidlc-test-case-design can now add API cases for this unit, then aidlc-task-breakdown.
