---
name: aidlc-test-strategy
description: QA skill, AI-DLC Phase 2 (Ideate), first step of the test track. Write the test plan from validated requirements, NFRs and the architecture before any code exists, covering scope, test levels per component, how each NFR is verified, environments and test data, automation approach in the project's own tools, entry and exit criteria with numbers, the severity and priority scale, the defect workflow and test risks. Use whenever the user asks for a test strategy, test plan, QA approach, quality plan, exit criteria, definition of release quality, severity scale, or "how will we test this", even if they only say "plan the testing".
---

# AI-DLC test strategy

In spec-driven development, QA decides how "done" will be proven before anyone builds. The plan
fixes the rules early: which level proves what, how each NFR is measured, and the numbers that
decide release. Agreeing on exit criteria now stops the release debate later from being about
feelings.

## Inputs

`aidlc/specs/NNN-slug/inception/requirements.md` (NFRs, constraints), `user-stories.md`, `units-of-work.md`,
`aidlc/specs/NNN-slug/construction/architecture.md` (components, integrations, failure modes) and ADRs when
they exist, and the screen inventory in `aidlc/specs/NNN-slug/design/flows.md` for UI work. Learn the repo's
test setup (runners, e2e and smoke scripts, CI). If requirements are not validated (G1), say so.

Work as the QA persona (`.claude/agents/aidlc-qa-agent.md`): plan from the spec and the running
product, not from developer source (R5).

## Stage 1: Clarify (then stop)

Ask only what is open, numbered, with options and a `(suggested)` default: risk appetite and release
cadence, which environments exist, test data rules (synthetic vs masked production), what is already
automated, NFR targets that lack numbers, compliance evidence needed, manual vs automated split,
who approves exit (PO and QA lead by default). Offer "use defaults" and wait.

In a run (`/aidlc-run`), these questions belong to the `decisions` round (framework section 3, Runs).

## Stage 2: Write the plan

Write `aidlc/specs/NNN-slug/qa/test-plan.md` from `references/test-plan-template.md`, starting with
`Status: Draft`. It must contain:

1. **Scope**: units and stories in and out, with the reason for anything out.
2. **Test levels** per component (unit, integration, API contract, end-to-end, exploratory) and what
   each level is responsible for proving. Prefer the cheapest level that proves a criterion.
3. **NFR verification**: one row per NFR with the method (load test, accessibility audit, security
   scan, failover drill, review), tool, environment, pass threshold and owner. An NFR nobody can
   measure is a finding for the PO, not a silent skip.
4. **Environments and test data**: where each level runs, how data is created and reset, no real
   personal data.
5. **Automation**: which cases are automated, where they live, how CI runs them, and the tag
   convention (test names carry `TC-nnn` and the AC ID `US-nnn.n`).
6. **Entry and exit criteria** with numbers (defaults: Must cases 100% pass, all cases ≥ 95%, open
   Critical 0, open Major 0, every Must AC proven by a passing case). These are the flags passed to
   `release_gate.py` in aidlc-release-readiness, so write them as numbers.
7. **Severity and priority scale** (Critical, Major, Minor, Trivial; with examples for this product)
   and the **defect workflow**: open → in-progress → fixed → closed or reopened, or accepted with a
   named person. QA closes defects (R7).
8. **Test risks** and mitigations.

## Stage 3: Validate

Summarise the levels, NFR methods and exit numbers, and ask the QA lead and Product Owner to
confirm. They approve it as part of Gate G2. Next: aidlc-test-case-design.
