---
name: aidlc-fast-lane
description: Developer and Product Owner skill, AI-DLC any phase. Take one small, low-risk change (one story, Tier 1-2 files) from intent to G3 on a single page, change.md, with one approval before the code and one after. Use for a small change, a quick fix with no defect, a copy or UI tweak, or when the user says fast lane, quick change, or "this is small".
---

# AI-DLC fast lane: one page, two approvals

A feature needs requirements, a spec and a plan as separate documents, because different people settle them. A small change does not: one page holds them all, one person approves it before the code (G1 and G2 together), and someone reviews the code after (G3). The checks on the code are the same as for any ticket; only the paperwork shrinks.

## It fits when

- one story, at most five criteria, at most `[develop] fast_max_files` files (10) and `fast_max_code_lines` changed lines of code (200);
- every file is Tier 1 or 2 in `docs/aidlc/risk-tiers.md`;
- no new component or dependency, no contract others rely on, no migration, no new access to personal, payment or secret data;
- `git revert` undoes it completely.

Anything else is the feature lane. When the code shows that one of these is not true, stop: that is the lane working, not a rule to get around.

## Before the code

1. Read the code it touches first; most questions are answered there, and sometimes the change is there already: then say so and stop. Create the folder: `aidlc_config.py new-feature "<slug>" --title "<Title>" --lane fast`. It writes `change.md` from `references/change-template.md`.
2. Fill the page. What the intent leaves open gets the safest default, as a line under Assumptions. Ask first only when a wrong guess would make the page useless, at most three questions, in one message.
3. `python3 .claude/skills/aidlc-fast-lane/scripts/change_check.py --root NNN`. Fix the FAILs. A FAIL about the lane's limits: say so and offer the feature lane.
4. **Stop.** Show the page itself, its assumptions first, and ask one person to approve it for G1 and G2. On their words (R4), run `aidlc_gate.py G2 --root NNN` and add **both** rows it prints with one Edit: they hold the page's fingerprint, so a later change to the page voids the approval.

## The code, without another stop

5. On a branch of its own: tests first, named with the criterion IDs, and the red run recorded (`test_first.py record-red --root NNN --ticket T-001 -- <command>`); then the code until green (`record-green`); then the project's baseline check. Commits end with `Task: NNN/T-001` and the model trailer.
6. Run the AI pre-review (`aidlc-code-review`) and fix or answer each finding. Prepare the review record `construction/reviews/T-001.md` (`aidlc-tier-review`).
7. `aidlc_gate.py G3 --root NNN --scope T-001 --base main`. **Stop** for the person who reviews it (R6).

After G3 the owner asks for the merge. A deployment still needs its own G5 when it ships.

## When it outgrows the lane

Move the page to `inception/change.md`, so the feature lane reads it as a source, tell the person why, and type `/aidlc-run NNN`. The approval of the page does not carry over: G1 and G2 are asked for again.

## Rules

- Never split a larger change into several pages to stay under the limits, and never raise them for one change (R8).
- Editing the page after the approval means asking again, even for one criterion.
- After two failed repairs at the same check, stop and show the log.
