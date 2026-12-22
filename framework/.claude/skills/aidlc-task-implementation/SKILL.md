---
name: aidlc-task-implementation
description: Developer skill, AI-DLC Phase 3 (Develop). Implement a task from an AI-DLC task breakdown. Picks the next ready task, assembles its context (story and acceptance criteria, NFRs, ADRs, domain model, OpenAPI operation, screen spec), plans briefly, implements test-first within the task scope, runs the project checks, and updates task status. Use whenever a developer says implement task, work on T-003, build the next task, start coding from the task list or tasks.md, continue the bolt, or implement a story or feature from analyzed requirements and design, even if they only say "let's code this".
---

# AI-DLC task implementation

By the time a task reaches a developer, Inception and design have already decided what to build and how it fits together. The developer's job, and this skill's, is to realize that decision faithfully: satisfy the task's acceptance criteria, honor the contract and architecture, and stay inside the task's scope. Surprises (conflicts, missing decisions, extra work) are reported, not silently absorbed, because silent deviations are how implementations drift away from the validated spec.

## Workflow

1. **Select the task.** If the user names one (`T-003`), use it. Otherwise list what is ready:
   ```bash
   python3 .claude/skills/aidlc-task-implementation/scripts/tasks_tool.py next aidlc/specs/NNN-slug/construction/tasks.md
   ```
   A task is ready when all its dependencies are Done and its unit has passed Gate G2 Spec Freeze in `aidlc/specs/NNN-slug/gates.md` (framework R1). If G2 is missing, say so and ask whether this is a spike or the user accepts building on an unfrozen spec. If the requested task has unfinished dependencies, say which and offer to do those first.
2. **Load context.**
   ```bash
   python3 .claude/skills/aidlc-task-implementation/scripts/tasks_tool.py context aidlc/specs/NNN-slug/construction/tasks.md T-003 --root aidlc/specs/NNN-slug
   ```
   This prints the task, its dependencies and status, the story text with acceptance criteria, NFR lines, referenced ADR decisions, matching OpenAPI operations, and screen spec/HTML paths. Read the referenced files fully when the snippet is not enough. Also learn the repo: README/CONTRIBUTING, lint and test configs, folder layout, similar existing code. Follow existing conventions over your own preferences; read `references/implementation-rules.md`.
3. **Check readiness.** Look for conflicts between sources (an acceptance criterion vs the API contract vs the screen spec), missing decisions, and unclear criteria. Ask at most a few blocking questions; for the rest state your assumptions in the plan. Never resolve a conflict by quietly picking a side.
4. **Plan briefly**: approach, files to add or change, tests to write, risks. For tasks sized L, show the plan and wait for a go-ahead; for S and M, state it and proceed.
5. **Mark in progress**: `python3 .claude/skills/aidlc-task-implementation/scripts/tasks_tool.py status aidlc/specs/NNN-slug/construction/tasks.md T-003 in-progress`.
6. **Implement test-first** using the aidlc-tdd-acceptance skill (automated test cases from `aidlc/specs/NNN-slug/qa/test-cases.md` that reference this task's stories are part of the work; tag them with their `TC-nnn`): tests derived from the acceptance criteria, then the minimum code to pass, then refactor. Implement exactly the contract (OpenAPI operation, domain invariants, error model); for UI, use the design tokens and the structure in the screen spec and HTML design.
7. **Run the checks** the repo already uses (tests, lint, type check, build; `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py get commands` lists them, `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py get services` says where each service lives and its port). Fix failures you caused; report pre-existing failures instead of hiding or "fixing" unrelated code.
8. **Hand off** to aidlc-code-review (self-review plus the fresh-context reviewer sub-agent), then a human review at Gate G3 by someone who didn't write the change, then aidlc-delivery-report to close the task.

## Scope discipline

- Do only what the task and its stories ask. Found extra work? Propose new task rows (with story/NFR links and estimates) instead of doing it.
- Don't change requirements, architecture, or contracts to make the code easier. If a change is warranted, describe it, link the driving problem, and suggest an ADR or a requirements change; the architect or product owner decides.
- Don't add dependencies, frameworks or patterns the architecture and ADRs didn't choose without flagging it.
- Never push (the guard refuses it; the person pushes). Never commit or merge unless the user asks. When they ask, end the commit message with one trailer line per task, `Task: NNN/T-003` (the feature number, since task IDs are per feature). `aidlc_status.py` uses it to flag a task still `todo` after its commit landed on the main branch. Never run destructive commands (dropping data, force-push, mass deletes) without explicit approval.

## When there is no repo or shell

If you can't access the project, write the files you would change into a scratch folder keeping the repo's relative paths, include the tests, and list how to run them and which commands you could not run. Say clearly that nothing was executed.

## Finishing message

Short: task ID, what changed, tests added and results, checks run, deviations or assumptions, new tasks proposed, and the next ready task.
