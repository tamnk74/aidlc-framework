---
description: Start a new AI-DLC feature from a business intent. Picks the lane, creates the folder, runs Phase 1 Analyze
argument-hint: "<intent in a sentence or two>"
disable-model-invocation: true
---

New work: $ARGUMENTS

1. If the intent is empty, ask for it (who wants what outcome) and stop.
   Then look whether the product already does it, or most of it: the README, the knowledge hub's pages, the routes and screens. If so, say what
   exists with its path, and ask what is missing before anything else.
2. Pick the lane (framework section 9: feature, small change, bug fix, spike, change request, security fix)
   and say why. Several features in one request: split them first (framework section 9, Several at once) and show the split. A bug goes to `/aidlc-fix`; a small change (one story, Tier 1-2) goes to `/aidlc-fast`; a change to a frozen spec goes to `/aidlc-cr`; stop there.
3. For the feature lane: create the folder with
   `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py new-feature "<short slug>" --title "<Title>"`.
   It takes the next number free in every worktree and branch (run `git fetch` first; never reuse one), prints the ports for its test stack, creates the gate log and adds the row to `aidlc/specs/README.md`.
4. Adopt the Product Owner persona (`.claude/agents/aidlc-po-agent.md`) and run the
   `aidlc-requirements-analysis` skill. Its questions come first: stop after asking them.
   Say that `/aidlc-run <NNN>` does the rest of Analyze up to G1 with one stop for review.
