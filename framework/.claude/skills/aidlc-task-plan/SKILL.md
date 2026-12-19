---
name: aidlc-task-plan
description: Developer skill, AI-DLC Phase 3 (Develop), the step between the ticket and the code. Read the repo and propose a short plan for one ticket covering approach, files with their risk tier, interfaces, migrations, the test surface per acceptance criterion, blast radius, rollback, and which agent runs it where, then stop until a person approves it, and later check that the diff stayed inside it. Use whenever the user says plan the ticket, plan T-003, what will you change, propose an approach, show me the plan first, or before any code is written for a ticket, even if they only say "how would you do this?".
---

# AI-DLC plan first, then approve

A plan is quick to read and catches a wrong approach while it is cheap. A large diff mostly catches typos. So in Kestrel no code is written for a ticket until a person has read its plan and said yes, and the diff is checked afterwards against what was approved.

## Workflow

1. **Read the ticket** (`construction/tickets/T-nnn.md`; `ticket_check.py --entry` must pass) and the unit's spec, contract and the ADRs it cites. An ADR is a settled decision: the plan follows it, or names it as a question to the Architect. It never quietly reopens it.
2. **Read the repo**, starting from the knowledge hub (`aidlc/knowledge/roles/developer.md`, the generated route and error pages). Find the existing pattern the change copies: a route in `src/server/http/routes.ts` with its `zod` schema, a writer behind `guardWrite`, a `<Name>View.tsx`. Name that file in the Approach.
3. **Write the plan** from `references/plan-template.md` as `construction/plans/T-nnn.md`:
   - **Files**: every file, with its tier from `docs/aidlc/risk-tiers.md`.
   - **Test surface**: one row per criterion at the ticket's level, with the test name carrying the criterion ID and why it will fail before the code exists.
   - **Blast radius**: callers, the `--read-only` path, prod contexts, the user's running instance.
   - **Agent and lane**: the model id, attended or unattended, the branch or worktree, and the task source (see `aidlc-agent-run`). Unattended work stays on Tier 1-2 files.
4. **Check** it: `python3 .claude/skills/aidlc-task-plan/scripts/plan_check.py --root NNN --ticket T-003`.
5. **Stop and ask for approval.** Show the plan in the conversation and ask the person to approve or revise it. Write `Approved by: <name> on <date>` and `Status: Approved` only after hearing their words (R4). A revision means a new plan, checked again.
6. **After the code**, re-run with the diff: `plan_check.py --root NNN --ticket T-003 --require-approved --base main`. A changed file outside the plan is scope creep: add it to the plan and ask again, or take it out of the diff. A Tier 3 file outside the plan fails.

## Rules

- No code before approval: the check fails a commit that changes code dated before the approval.
- The plan stays short: if it is longer than one screen, the ticket is too big (`aidlc-ticket-contract`).
- The agent never approves its own plan, and never takes "looks fine" about something else as approval of this one.
