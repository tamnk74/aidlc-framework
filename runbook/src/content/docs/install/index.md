---
title: Install overview
description: What the AI-DLC installer does, what you need, and a copy-paste quick start.
---

The framework is a package you install into any git project. It adds Claude Code skills, agents and slash
commands, plus standard-library Python checkers for each phase, and it keeps them up to date without overwriting
what you changed. It is for Claude Code only: everything lives in the `.claude/` layout.

## You need

- Python 3.11 or newer (the installer and every checker use only the standard library).
- git, on your `PATH`. The project should be a git repository: some checkers read history.
- Claude Code.

## Quick start

```sh
git clone https://github.com/tamnk74/aidlc-framework.git ~/aidlc-framework
python3 ~/aidlc-framework/install.py install /path/to/your/project --ci
```

The installer detects your stack and commands, writes the project files once, and runs two checks
(`aidlc_config.py validate` and the framework doctor). Both must pass. Then open the project in Claude Code:

1. `/aidlc-adopt`: tell the framework what only you know (commands, what a release is, who approves, the safety
   rules, the paths a person must line-review).
2. `/aidlc-new <your first intent>`: start a feature; Claude picks the lane.
3. `/aidlc-run <NNN>`: every step to the next gate, one round of questions at a time.
4. `/aidlc`: where things stand and what comes next.

Commit what the installer wrote, including `aidlc/.framework-manifest.json`.

## In this section

| Page | Read it for |
|---|---|
| [Install a project](/aidlc-framework/install/install/) | Every option, what is detected, what is written |
| [Upgrade, status and uninstall](/aidlc-framework/install/upgrade/) | Keeping the framework current without losing your edits |
| [Adopt a project](/aidlc-framework/install/adopt/) | What `/aidlc-adopt` asks and records |
| [Profiles](/aidlc-framework/install/profiles/) | Layering extra files and checks over the core |
