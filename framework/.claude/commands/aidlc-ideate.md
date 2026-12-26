---
description: AI-DLC Phase 2 Ideate. Decisions, design, architecture and test tracks, the unit specs and the task plan, ready for G2 Spec Freeze
argument-hint: "<NNN> [decisions|design|architecture|test|spec|plan|check]"
disable-model-invocation: true
---

Phase 2 Ideate for `$ARGUMENTS`. Ideate turns the signed-off brief into a plan an agent can execute: a design
note with the rejected alternatives, an ADR per significant decision, the API and data contract, and one spec per unit.

1. Check that G1 is approved for the feature (status script). If not, stop and point to `/aidlc-gate G1`.
2. Pick the track: the one named in the arguments, or else the first unfinished one. Run its steps in order, as
   its role, one skill per turn, and ask before starting the next:
   - **decisions** (Architect), first: `aidlc-design-decisions`, i.e. `/aidlc-decisions` → `/aidlc-options` → the
     person chooses → `/aidlc-adr` (uses `aidlc-adr-records`)
   - **design** (Designer; only when the feature has a UI): `aidlc-design-brief` → `aidlc-visual-direction` (only
     when there is no design system; `/aidlc-direction`) → `aidlc-prototype` (when the
     question needs real users; `/aidlc-prototype`) → `aidlc-screen-specs` → `aidlc-html-design` →
     `aidlc-design-critique` (`/aidlc-critique`) → `aidlc-design-traceability`. If the project has no `design-hub/`, the other `design-hub-*` skills are skipped unless one is created.
   - **architecture** (Architect): `aidlc-architecture-design` (only for a feature that changes the system's shape;
     otherwise the design note is enough) → for work too complex to slice into tasks, `/aidlc-breakdown` (`aidlc-technical-breakdown` →
     `aidlc-spike` → `aidlc-build-sequence`) → `aidlc-diagrams` (`/aidlc-diagram`) → `aidlc-domain-api-design` per unit
     (`/aidlc-contract`, plus the project's contract check if it has one) → `aidlc-threat-model` when the feature adds attack
     surface or a decision is Tier 3
   - **test** (QA): `aidlc-test-strategy` → `aidlc-test-case-design`
   - **spec** (Architect), per unit, once its contract and test cases exist: `aidlc-agent-spec` (`/aidlc-spec`)
   - **plan** (Architect + Developer), last: `aidlc-task-breakdown`, slicing each unit's spec into tasks, one `STEP-n` at a time when there is a breakdown
   - **check**: `/aidlc-ideate-check`, every checker plus a fresh-context critic against the brief
3. Decisions come first. Design and test can run in parallel with architecture; architecture reads the screens
   when they exist, and tests read both.
4. When every track, spec and the plan are done and the check is clean, say: G2 is ready, type
   `/aidlc-gate G2 <NNN> [UOW-n]`.
