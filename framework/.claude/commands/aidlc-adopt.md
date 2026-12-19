---
description: AI-DLC, right after installing the framework in a project. Scan for what the project still has to tell it (commands, release, approvers, safety rules, risk tiers, optional checkers) and fill each in with the owner, one item at a time
argument-hint: "[scan | <item>]"
disable-model-invocation: true
---

Tailor the AI-DLC framework to this project (`$ARGUMENTS`, default scan then fill in) with the `aidlc-adopt` skill.

1. `python3 .claude/skills/aidlc-adopt/scripts/adopt_scan.py`. With `scan`, show the table and stop.
2. Read `README.md`, the build file, the CI workflow and the instruction file. Then take the `todo` items in
   order and ask the owner for what only they know: the commands, what a release is here, who approves each
   gate, what the product must never do and always do, and the paths a person must line-review.
3. Write each answer where it belongs (`aidlc/config.toml`, the instruction file, `docs/aidlc/risk-tiers.md`) and
   show the diff. The owner approves each one before you move on.
4. `check` items are generated: show them and ask the owner to confirm. `optional` items switch on a checker:
   offer them, never push.
5. Write `docs/aidlc/adoption.md` (one line per item, its name in backticks) only for items the owner approved.
   Run `aidlc_config.py validate` and the scan again; report what is left.
