---
name: aidlc-delivery-report
description: Developer skill, AI-DLC Phase 3 (Develop). Close out an implemented AI-DLC task. Checks the definition of done, marks the task done in tasks.md, drafts the commit message and pull request description with story, criterion and task traceability, records deviations and newly discovered tasks, and reports bolt progress with remaining effort and blockers. Use whenever the user says task is done, finish the task, prepare the PR, write the commit message or PR description, update task status, bolt progress, sprint or bolt report, what's left, or hands off a finished implementation, even if they only say "wrap this up".
---

# AI-DLC delivery and reporting

Finishing a task is more than stopping coding. The trail that makes AI-DLC work later (reviewers, the next developer, the product owner) is created here: a verified definition of done, a status that matches reality, a PR that explains which stories and criteria it delivers, and an honest list of deviations and new work. Keep it short and factual.

## Workflow

1. **Verify the definition of done** (`references/definition-of-done.md`). Don't take it from memory; check it:
   - all acceptance criteria in scope have passing tests (`ac_test_coverage.py` from aidlc-tdd-acceptance exits 0)
   - tests, lint, type check and build pass; the diff guard from aidlc-code-review is clean of blockers
   - contract, docs, migrations and config updated; observability added where the task says
   - review findings of Blocker and Major level are fixed or explicitly accepted by the user
   - a human other than the author approved the change at Gate G3 (a G3 row in `aidlc/specs/NNN-slug/gates.md`), or the user says the review happens on the PR
   If an item fails or can't be verified, say so; do not mark the task done. Use `blocked` with a note when something outside the developer's control stops it.
2. **Update the status** in tasks.md:
   ```bash
   python3 .claude/skills/aidlc-delivery-report/scripts/bolt_report.py aidlc/specs/NNN-slug/construction/tasks.md --set T-003 done --note "PR #42"
   ```
   (`--set` accepts todo, in-progress, done, blocked.)
3. **Draft the commit message and PR description** from `references/pr-template.md`, using real facts: what changed and why, the task, stories and criteria delivered (`US-001.1, US-001.2`), how it was tested (commands and results), deviations from the spec, risks and rollback. Commit messages follow the repo's own convention (see `CLAUDE.md`) and end with the trailers `Task: NNN/T-003` and the model (`references/pr-template.md`): the lane, review and release checks find the work by them. Only create commits, push, or open a PR if the user asks; otherwise present the text for them to use.
4. **Record deviations and discoveries.** Deviations from requirements, contract, or ADRs go in the PR and, if they change a decision, as an ADR proposal (aidlc-adr-records). New work found while implementing becomes proposed task rows with story/NFR links and estimates; don't add them to the plan without the user's agreement.
5. **Report bolt progress** when asked, or after finishing a task:
   ```bash
   python3 .claude/skills/aidlc-delivery-report/scripts/bolt_report.py aidlc/specs/NNN-slug/construction/tasks.md
   ```
   It shows done vs remaining effort (overall and per unit), tasks by status, blocked items with notes, and the tasks that are ready next. Add a short narrative: what is on track, what is at risk, what decision is needed from whom.

## Hand over a build

When a feature, or several, was built in one go, the owner comes back later and has to decide with fresh eyes. Leave one page,
`aidlc/specs/NNN-slug/handover.md`, from `references/handover-template.md`: how to start it, what to try first, what was decided for them,
what is known to be wrong, and which gates wait. Try the start command yourself from a clean checkout before you write it down. In the
message, give the page's first two parts and the link, not a list of files.

## Tone of reports

Factual and brief: numbers first, then risks, then asks. No celebratory padding. Say "not verified" where it wasn't, since false confidence in a status report costs the whole team later.
