---
title: Install overview
description: What the AI-DLC installer does, what you need, and a copy-paste quick start.
---

The framework is a package you install into any git project. It adds Claude Code skills, agents and slash
commands, plus checkers for each phase, in Python or in Node.js, and it keeps them up to date without overwriting
what you changed. It is for Claude Code only: everything lives in the `.claude/` layout.

## You need

- Python 3.11 or newer (the installer and every checker use only the standard library). No Python? Take
  [the Node.js version](/aidlc-framework/install/node/).
- git, on your `PATH`. The project should be a git repository: some checkers read history.
- Claude Code.
- The GitHub command line, `gh`, signed in as someone who can read the framework's repository.

## Quick start

From the root of your project, with the GitHub command line signed in (`gh auth login`):

```sh
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - install . --ci
```

Nothing to clone. Other ways to sign in, choosing a version, and what to do when it fails: [Install from GitHub](/aidlc-framework/install/from-github/).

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
| [Install from GitHub](/aidlc-framework/install/from-github/) | One command, no clone: install, upgrade, pin a version |
| [Install a project](/aidlc-framework/install/install/) | Every option, what is detected, what is written |
| [Upgrade, status and uninstall](/aidlc-framework/install/upgrade/) | Keeping the framework current without losing your edits |
| [The Node.js version](/aidlc-framework/install/node/) | The same framework without Python, and how to switch |
| [Adopt a project](/aidlc-framework/install/adopt/) | What `/aidlc-adopt` asks and records |
| [Profiles](/aidlc-framework/install/profiles/) | Layering extra files and checks over the core |
