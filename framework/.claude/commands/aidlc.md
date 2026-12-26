---
description: AI-DLC status, read-only. Without a number, every feature with its phase, next step, owner and next gate; with one, that feature step by step
argument-hint: "[NNN]"
disable-model-invocation: true
---

Show where things stand for `$ARGUMENTS`, with the `aidlc-workflow-status` skill. Read-only: write nothing, run no other skill.

1. Without a number: `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_status.py --worktrees`, one line per feature,
   also those built in another git worktree, and which of them wait for a person's decision.
   With one: the same script with `--root <NNN>`, that feature's steps (missing, draft, validated), stale artifacts and gates.
2. Say in plain language: the phase reached, what is still a draft or stale, the next gate and who approves it.
3. End with the one command to type next: `/aidlc-next <NNN>` for a step, `/aidlc-gate <G> <NNN>` for a gate. With no
   feature yet: `/aidlc-adopt` when `docs/aidlc/adoption.md` does not exist, otherwise `/aidlc-new <intent>`. Then stop.
