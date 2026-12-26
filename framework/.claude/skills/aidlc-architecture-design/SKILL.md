---
name: aidlc-architecture-design
description: Architect skill, AI-DLC Phase 2 (Ideate), architecture track. Design the system architecture from validated AI-DLC Inception outputs (requirements, NFRs, user stories, units of work) and design outputs. Clarifies architecture drivers first, compares options with trade-offs, then produces a traceable architecture document with C4 diagrams in Mermaid, unit-to-component mapping, NFR tactics, deployment and risks. Use whenever the user asks for system design, solution architecture, high-level design, technical architecture, tech stack selection, C4 diagrams, or starts Phase 2 Ideate from validated requirements, even if they only say "design the system".
---

# AI-DLC architecture design

In AI-DLC's Ideate phase (architecture track) the AI proposes a logical architecture and the team validates it (mob construction). The value is not the diagrams, it is that each decision is tied to a requirement, an alternative was considered, and the architect, not the AI, made the call on the trade-offs. So this skill asks first, proposes options with reasons, waits for validation, and only then writes the document.

## Stage 1: Load context

Read `aidlc/specs/NNN-slug/inception/` (requirements, NFRs, stories, units of work) and, if present, `aidlc/specs/NNN-slug/design/` (design brief, screen specs, which reveal data needs and real-time or offline behavior). For a brownfield system also read what the user provides: existing architecture docs, repo structure, deployment notes. If requirements are missing or Draft, say so and suggest aidlc-requirements-analysis; don't invent NFRs.

Extract the **architecture drivers**: top functional capabilities, NFRs with numbers (load, latency, availability, security/compliance, data residency), constraints (stack, cloud, team skills, deadline, budget), integrations, and the unit-of-work boundaries.

## Stage 2: Clarify (then stop)

Ask only what is still open, numbered, with options and a suggested default (`references/architecture-questions.md` lists categories): hosting and cloud, team skills and size, existing systems and integration points, scale and growth, data sensitivity and residency, availability and recovery targets, buy vs build, mandated technologies, observability and operations model, budget guardrails. Offer a "use defaults" path. Do not propose an architecture until the user answers; at most one follow-up round.

## Stage 3: Options and recommendation (validate)

1. Turn the top 3-5 NFRs into **quality scenarios** (source, stimulus, response, measure), for example "At peak, 500 concurrent users search; p95 under 2 s".
2. For each significant decision (architecture style, data store, integration pattern, auth, frontend delivery, hosting), give 2-3 options with a short trade-off table against the quality scenarios and constraints, then a recommendation with the main reason. Prefer the simplest architecture that meets the drivers; a modular monolith is a legitimate answer. Name the risk of the recommended option.
3. Mark each as an **ADR candidate**. Present the decisions and ask the user to confirm or change them. Don't write the full document before this gate.

In a run (`/aidlc-run`), stages 2 and 3 belong to the `decisions` round (framework section 3, Runs).

## Stage 4: Write the architecture

Write `aidlc/specs/NNN-slug/construction/architecture.md` using `references/architecture-template.md`. For a brownfield system it describes this feature's changes; read `aidlc/specs/system/architecture.md` for the current system and add the feature's row there. Required elements:

- Context and container diagrams (C4 levels 1 and 2) in Mermaid; component view only for complex units
- **Unit-to-component mapping**: each unit of work maps to the components it builds, so units stay independently buildable
- **NFR traceability**: for every NFR the tactic, the component(s), and how it will be verified (test, load test, fitness function)
- Data overview (stores, ownership, sensitive data, retention), integration and API style, security model (authn/z, secrets, encryption) with a short threat model (STRIDE per trust boundary), deployment topology, observability, failure modes and recovery
- Assumptions, risks with mitigations, and the ADR index (create the records with the aidlc-adr-records skill)

Start the file with `Status: Draft`; the Architect moves it to `Validated on <date>` as part of Gate G2. Stay at logical architecture: pick technologies where drivers demand it and state why, but leave detailed design of each unit to aidlc-domain-api-design. Then suggest the next step: aidlc-technical-breakdown when the change is too complex to slice into tasks (several components change, or data moves while the system is in use), otherwise domain and API design for the first unit, aidlc-threat-model when the feature adds an endpoint, a trust boundary, money movement, personal data or an AI tool call (the short STRIDE table is enough otherwise), the test track (aidlc-test-strategy) if not started, and the task breakdown once units are designed.

## Guardrails

- Every claim about capacity or cost is marked as an estimate with its assumption.
- If two NFRs conflict (strict latency vs strong consistency), surface the conflict and the choice made, do not hide it.
- Fewer moving parts beats elegance: each added component needs a requirement that justifies it.
