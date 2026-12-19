---
description: AI-DLC, right after installing the framework in a project. Scan for what still describes Kestrel (the project it was written in) and retarget the wording, risk tiers, commands and Kestrel-shaped checkers to this project, file by file, for the owner to approve
argument-hint: "[scan | <file or skill to adapt>]"
disable-model-invocation: true
---

Retarget the AI-DLC framework for this project (`$ARGUMENTS`, default scan then adapt) with the `aidlc-adopt` skill.

1. `python3 .claude/skills/aidlc-adopt/scripts/adopt_scan.py`. With `scan`, show the table and stop.
2. Read `README.md`, the build file, the CI workflow and the instruction file. Ask the owner for the safety
   contract, the paths a person must line-review, the build/test/lint commands, what a release is here, and who
   approves each gate. Record the answers in `aidlc/config.toml`, `docs/aidlc/risk-tiers.md` and the instruction
   file (a diff for them to accept).
3. Take the files in the scan's order, prose first. For each, show a diff of wording only (reword, delete, or
   keep with a reason). Never change a rule, a gate, a checker's meaning or a script's behaviour. They approve
   each file before you move on.
4. Checkers that read Kestrel-shaped input (logs, USAGE, routes, smoke): point them at the project's equivalent
   or leave them unused and drop their commands. Prefer dropping when unsure.
5. Write `docs/aidlc/adoption.md` (one line per adapted file, its path in backticks) only for files the owner
   approved. Run `aidlc_doctor.py` and the scan again; report what is left.
