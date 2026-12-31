---
description: Start a new AI-DLC feature from a business intent. Picks the lane, creates the folder, runs Phase 1 Analyze
argument-hint: "<intent in a sentence or two, or an epic: <initiative>/EP-n>"
disable-model-invocation: true
---

New work: $ARGUMENTS

1. If the intent is empty, ask for it (who wants what outcome) and stop.
   For an epic (`<initiative>/EP-n`), the intent is its outcome and `Done when` in `aidlc/product/<initiative>/epics.md`. Say so if that file is
   still a draft or an epic it depends on has not started. A request too big for one feature (several outcomes, or over about eight stories) goes to `/aidlc-epics` first.
   Then look whether the product already does it, or most of it: the README, the knowledge hub's pages, the routes and screens. If so, say what
   exists with its path, and ask what is missing before anything else.
   An epic takes the feature lane: go to step 3.
2. Pick the lane (framework section 9: feature, small change, bug fix, spike, change request, security fix)
   and say why. Several features in one request: split them first (framework section 9, Several at once) and show the split. A bug goes to `/aidlc-fix`; a small change (one story, Tier 1-2) goes to `/aidlc-fast`; a change to a frozen spec goes to `/aidlc-cr`; stop there.
3. For the feature lane: create the folder with
   `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py new-feature "<short slug>" --title "<Title>"`.
   It takes the next number free in every worktree and branch (run `git fetch` first; never reuse one), prints the ports for its test stack, creates the gate log and adds the row to `aidlc/specs/README.md`.
   For an epic, write the folder's name in its `**Feature:**` field.
   **Told to build without stopping** ("keep going", "don't wait for me", "I'll approve later")? Then read "Building ahead" in
   `.claude/skills/aidlc-workflow-status/SKILL.md` and follow it instead of stopping after the questions below. It is an order to
   build, not an approval: write no gate row.
4. Adopt the Product Owner persona (`.claude/agents/aidlc-po-agent.md`) and run the
   `aidlc-requirements-analysis` skill. Its questions come first: stop after asking them.
   Say that `/aidlc-run <NNN>` does the rest of Analyze up to G1 with one stop for review.
