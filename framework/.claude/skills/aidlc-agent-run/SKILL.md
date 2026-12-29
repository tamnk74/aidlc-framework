---
name: aidlc-agent-run
description: Developer skill, AI-DLC Phase 3 (Develop). Pick the coding agent and the lane for an approved plan, attended in the conversation or unattended as the aidlc-coder-agent sub-agent in its own git worktree, then have it build in a small batch that stays under the size cap, with every commit naming its task and its model, and check the batch with a script. Use whenever the user says implement the plan, build T-003, run it in a worktree, hand this to an agent, run it unattended, is the diff too big, or check the commits, even if they only say "go build it".
---

# AI-DLC agent run: the right agent, a small batch

The plan says what will change. This step decides who changes it and where, and keeps the result small enough for a person to review properly. The agent here is Claude Code; the choice is between an **attended** run, in this conversation with the person watching, and an **unattended** run, where the `aidlc-coder-agent` sub-agent works alone in a git worktree and returns a diff.

## Choose by fit

| Work | Lane | Why |
|---|---|---|
| A Tier 3 file (`docs/aidlc/risk-tiers.md`): guards, flags, secrets, auth | **attended** only | a person writes or line-reviews it; it is never on the unattended safe class |
| A write path, a new route, a new state file | attended | the person watches the plan turn into code |
| Tier 1-2 work with a clear plan and tests: a view, a read-only route, copy, a refactor with green tests | unattended in a worktree | safe class: it cannot reach production, and the diff comes back for review |
| A spike or "explain this" | attended, no commit | it answers a question; it ships nothing |

The unattended agent never runs against real infrastructure, never starts or stops the user's running servers, never pushes, never merges.

## Workflow

1. **Check the plan is approved**: `plan_check.py --root NNN --ticket T-003 --require-approved`. No approval, no code (R1).
2. **Pick the lane** from the table and write it in the plan's `Agent and lane` (model id, worktree or branch, task source), if it is not there yet.
3. **Run it.**
   - *Attended*: on the feature branch, follow `aidlc-task-implementation` with `aidlc-tdd-acceptance`: the tests first and a recorded red run (`test_first.py record-red`), then the code until green.
   - *Unattended*: dispatch the `aidlc-coder-agent` sub-agent with `isolation: "worktree"` and a brief that holds the ticket path, the plan path, the base branch and the size cap, and nothing from the conversation it does not need. A worktree can start from an older commit than the base's tip: the brief tells the agent to compare `git rev-parse HEAD` with the base's tip first and, if they differ, to stop and say so; `batch_check.py` warns when the branch is behind the base. The brief also says to build fake keys and passwords in tests from pieces (`'AKIA' + '...'`), because a secret scan reads every commit and a made-up sample fails it like a real one. It works test-first in its worktree, commits with the trailers below, and returns its branch, the diff stat and the check results. Read its diff in full before anything else: you are accountable for code you did not type.
4. **Commit** in small steps, each ending with the trailers:
   ```
   Task: NNN/T-003
   Co-Authored-By: Claude <model> <noreply@anthropic.com>
   ```
   A commit a person wrote says `Model: none`.
5. **Check the batch**:
   ```bash
   python3 .claude/skills/aidlc-agent-run/scripts/batch_check.py --root NNN --ticket T-003 --base main
   ```
   Over the cap (`[develop] max_code_lines`, default 400 lines of non-test code) means the ticket was too big: split it (`aidlc-ticket-contract`), do not raise the cap for one change.
   It also fails when the commits name a task that does not exist, or one that was already done when the change began: new work needs a
   task of its own. It never passes on nothing: when no commit names the ticket, it says so.
6. **Stop after two failed repair attempts** at the same check and report the failure log to the person.

## Rules

- One ticket per branch or worktree when several people or agents work at once; the worktree is discarded after merge. A feature branch may
  hold several tickets, one after another, but never two in one commit: `batch_check.py`, `tier_check.py` and `mutation_check.py` then
  measure the commits that name the ticket, also after the merge, and each ticket still gets its own review.
- Agents share one computer. Before starting another that builds, tests or runs a model, check cores, free memory and load:
  at most one per 4 cores and per 8 GB, and beyond the first only while load is below the core count (framework.md, section 9).
- Several agents building several features: each diff gets the fresh-context review (`aidlc-reviewer-agent`) and passes the baseline check **before** it is stacked onto the others. A review left to the end finds the same mistake copied across features, and every fix then has to be carried through the stack.
- One agent at a time uses a shared test environment (a test cluster, database or port); the others run unit tests only.
- The size cap counts code, not records: `aidlc/` files, lockfiles and snapshots do not count.
- Never weaken, skip or delete a test to go green (R8). Never edit outside the plan's files without asking.
