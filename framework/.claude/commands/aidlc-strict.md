---
description: AI-DLC - turn strict mode on or off, or say whether it is on. Strict mode accepts no gate approval in advance and no merge of product code that lacks a gate
argument-hint: "[on|off]"
disable-model-invocation: true
---

Strict mode. The argument is `$ARGUMENTS`: `on`, `off`, or nothing to ask.

1. Run `python3 .claude/skills/aidlc-workflow-status/scripts/aidlc_config.py strict $ARGUMENTS`. With `off`, the person is asked
   to confirm; do not write `aidlc/config.toml` another way if they say no.
2. Report the line it prints. If it says strict mode is still on, say where it is set (the default branch, the personal file,
   or `[project] mode = "team"`) and what would change it. Change none of those unless asked.
3. When it changed the file, remind them to commit it and bring it to the default branch.
