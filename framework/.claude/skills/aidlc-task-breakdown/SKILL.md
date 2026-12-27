---
name: aidlc-task-breakdown
description: Architect and Developer skill, AI-DLC Phase 2 (Ideate), last step before Gate G2 Spec Freeze. Break AI-DLC units of work, user stories, designs and architecture into an ordered, estimated, traceable task list grouped into bolts (short build cycles), with dependencies, critical path, test tasks and a CSV export for Jira or other trackers. Use whenever the user asks to break down tasks, create a backlog, plan the build, make a work breakdown, sprint or bolt plan, estimate work, sequence the implementation, or prepare developer tasks from requirements, design or architecture, even if they only say "what do we build first".
---

# AI-DLC task breakdown

Inception said what to build, design and architecture said how it should look and fit together. This skill converts that into work a developer (or an AI agent) can pick up: small, ordered, testable tasks, each traceable to a story and the design decisions behind it. AI-DLC measures work in **bolts** (hours to days, not weeks), so tasks are sized to fit inside one.

## Inputs

`aidlc/specs/NNN-slug/inception/` (stories, units, NFRs), the project config (`python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py get repositories` and `services`: name the repository and service each task changes), `aidlc/specs/NNN-slug/construction/architecture.md`, per-unit `domain-model.md`, `openapi.yaml`, `adr/`, `aidlc/specs/NNN-slug/design/screens` plus HTML for UI work, and `aidlc/specs/NNN-slug/qa/test-cases.md` (automated cases become test tasks; put their `TC-nnn` in Refs). If a needed input is missing (no architecture, no unit design), say what the plan would lack and either ask for it or mark the affected tasks as "design needed" with a spike task.

**Is it too complex to slice yet?** Several components or repositories, data that moves while the system is in use, a part nobody knows how
to build: run `aidlc-technical-breakdown` first. Slicing cannot fix a cut in the wrong place. When `construction/breakdown.md` exists, plan
one `STEP-n` at a time in its order, detailed for the first step and coarse for later ones, and put the `STEP-n` and `CMP-n` of each task in Refs.

## Workflow

1. **Pick the scope**: one unit (default: next in build order) or the whole plan. Ask the user only if unclear.
2. **Slice by story, then by layer.** For each story in scope create the tasks needed to make its acceptance criteria true, vertically sliced where possible (a thin path through UI, API, data) rather than horizontal layers that deliver nothing until the end. Where a person will use the result, bolt 1 is the thinnest path they can run themselves, and it ends with them trying it (framework.md, section 9, "Try it early"). Typical task types: `setup` (enablers, infra, CI), `backend`, `frontend`, `data`, `integration`, `test`, `security`, `ops`, `spike`, `docs`.
3. **Add the tasks teams forget** (see `references/task-checklist.md`): test tasks derived from acceptance criteria (BDD scenarios), NFR verification (load test, accessibility check, security scan), data migration, observability, error and empty states from the design, ADR follow-ups, and a design-system/token step for UI.
4. **Size.** Use S (about 4h), M (about 1 day), L (about 2 days), or hours. Anything bigger than L must be split; the checker flags XL. `.claude/skills/aidlc-technical-breakdown/references/split-patterns.md` ("Splitting a task that is still too large") says how, by the reason it is large. State the assumption behind estimates (who builds it, AI-assisted or not).
5. **Order.** Set dependencies explicitly; keep them to real technical blockers. Group tasks into bolts by dependency level and capacity, with the riskiest and most blocking work first. Surface the critical path.
6. **Write** `aidlc/specs/NNN-slug/construction/tasks.md` with the table format in `references/task-checklist.md`, a Mermaid dependency graph, and the bolt plan.
7. **Check**:
   ```bash
   python3 .claude/skills/aidlc-task-breakdown/scripts/tasks_check.py --root NNN \
     --csv aidlc/specs/NNN-slug/construction/tasks.csv
   ```
   It validates IDs and dependencies, detects cycles, checks that every story and NFR is covered by tasks, flags oversized tasks, computes the critical path and bolt waves, and exports a CSV for importing into a tracker. Fix errors and re-run.
8. **Present** for validation: total effort by unit, the first bolt in detail, the critical path, and the risks (spikes, unknowns, external dependencies). The user approves the plan; adjust and re-run on feedback.
9. **Prepare Gate G2 Spec Freeze.** The plan is the last Ideate artifact. Hand over to aidlc-workflow-status to assemble the gate pack (architecture, ADRs, contracts, design traceability, test cases, this plan) for the Architect, PO, QA lead and Design lead. Tasks start only after G2 (framework R1).

## Task quality bar

- Starts with a verb, names the outcome ("Implement POST /bookings with conflict check"), and has a clear done condition (the story criteria it satisfies, `US-001.1`, or a test that passes).
- Traces to stories and NFRs, and links the component, operation or screen it implements (`SCR-001`, `createBooking`).
- Independently testable and mergeable; no task that only makes sense after three others.
- Enabler tasks (setup, CI) have no story but say which tasks they unblock.

## Notes

- Estimates are the team's to own: present them as a first proposal and invite correction.
- When requirements change, update tasks in place and re-run the check; it shows drift as uncovered stories or orphan tasks.
