---
name: aidlc-ticket-contract
description: Developer and Architect skill, AI-DLC Phase 3 (Develop), first step. Slice an approved spec into thin tickets that can each be merged and reverted on their own, and write each as a ticket contract with its Given/When/Then criteria and the test level each needs, the data it touches, its risk tier, its flag and its rollback, then check it with a script. Use whenever the user says slice the spec, make tickets, ticket contract, break the unit into PRs, what is the first ticket, or starts Develop after G2, even if they only say "where do we start coding?".
---

# AI-DLC ticket contract

A spec says what a unit must do. A ticket says what one pull request will do, and it is the contract everything after it is checked against: the plan must cover its criteria, the tests must prove them at the level it names, the review must match its tier, and its rollback must work. A ticket that is vague here makes every later step argue.

Kestrel's reading: one ticket is one `T-nnn` row of `construction/tasks.md` (made by `aidlc-task-breakdown` before G2), written out in full as `construction/tickets/T-nnn.md`. There is no feature-flag service; the "flag" is an existing CLI flag, a new one the spec adds, or `none` with a reason.

## Workflow

1. **Check the entry criteria.** G2 approved for the unit in `gates.md` (R1); the unit has `construction/UOW-n/spec.md` (`aidlc-agent-spec`) and its contract; `docs/aidlc/risk-tiers.md` maps the paths it touches. If any is missing, stop and say which: Develop does not start on an unapproved spec.
2. **Slice.** Read the spec, the contract and `tasks.md`. A good slice is thin and vertical: one route plus its view and tests, not "all the routes". It merges alone, leaves `main` working and reverts alone. Split a task estimated L or XL, and add the new rows to `tasks.md` (Developer owns it; R2).
3. **Write each ticket** from `references/ticket-template.md`:
   - **Acceptance criteria**: copy the criteria from `inception/user-stories.md` word for word. Never reword one; a criterion that looks wrong goes to the PO as a change request (R3, R8). Give each the **level** of the test that proves it: `unit`, `int` (k3s), `contract` (a route's request and response shape) or `e2e` (browser). A criterion that crosses a boundary (the Kubernetes API, a Google API, a `KESTREL_*_FILE`) needs more than a unit test.
   - **Data touched**: each kind of data, read or write, and its class. Secret values are never shown (Forbidden); a ticket that reads them is Tier 3. A Google Cloud write other than the Cloud Run traffic split or the GKE node pool size stops here and goes to the owner.
   - **Files**: from the spec's Files table.
   - **Risk tier**: the highest tier of its files in `docs/aidlc/risk-tiers.md`. Tier 3 means a threat model at G2 and a line-by-line human review at G3.
   - **Flag** and **Rollback**: what turns it off without a revert, and how to undo it after merge.
4. **Check**:
   ```bash
   python3 .claude/skills/aidlc-ticket-contract/scripts/ticket_check.py --root NNN --ticket T-003
   python3 .claude/skills/aidlc-ticket-contract/scripts/ticket_check.py --root NNN --all   # no criterion left out
   ```
   Fix every FAIL. A WARN is a question to answer, in the ticket or to the person.
5. **Mark it Ready** (`Status: Ready`) only when the check passes, then run `--entry`. The next step is the plan (`aidlc-task-plan`).

## Rules

- One ticket, one pull request. A ticket that needs two PRs is two tickets.
- The ticket never widens the spec. A file, route or error code the spec does not have is a question to the Architect, not a line in the ticket.
- Name IDs, not prose: criteria `US-n.m`, test cases `TC-nnn`, decisions `D-n` (R12).
