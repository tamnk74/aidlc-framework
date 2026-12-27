---
title: The Node.js version
description: Install and run the framework in a project that has Node.js and no Python, or switch a project to it.
---

The framework's checkers, its guard and its commit check exist twice: in Python and in Node.js. They read the same files, print the same
answers and stop at the same things. Take the Node.js version when your team has Node.js and does not want Python as well.

## You need

- **Node.js 22.13 or newer.** Check with `node --version`. There are no packages to install.
- git, Claude Code and, for a team on GitHub, `gh`, as for [every install](/aidlc-framework/install/).

## Install

From the root of your project:

```sh
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.mjs | node - install . --ci
```

Or from a clone: `node install.mjs install <project> --ci`. Every option in [Install a project](/aidlc-framework/install/install/) works
here. The two checks at the end must both say `ok`.

## Switch a project

Commit your work first, then:

```sh
node install.mjs upgrade <project> --runtime node --dry-run     # see what would change
node install.mjs upgrade <project> --runtime node
```

- The Python scripts go and the Node.js ones take their place. A script you edited is kept, and the output names it: make the same change in
  the `.mjs` file, then delete the old one.
- The guard's entry in `.claude/settings.json` and the commit check change over. A commit hook of your own is not touched: the output gives
  the line to replace.
- **Your workflow in `.github/workflows/aidlc.yml` is yours, so it is not changed.** Put `actions/setup-node` in place of
  `actions/setup-python`, `node` in place of `python3`, and `.mjs` in place of `.py`. The output lists every file of yours that still
  runs the old scripts.
- **With a knowledge hub**, run `node .claude/skills/aidlc-knowledge-hub/scripts/kb_build.mjs build` once: the generated pages name the
  script that wrote them.

Like every `upgrade`, this installs the latest release; add `--local` for your clone's own files.

`--runtime python` switches back. Without `--runtime`, an upgrade keeps the version the project has, whichever installer you run.

## What is different

| | Python version | Node.js version |
|---|---|---|
| Run a script | `python3 .claude/skills/.../aidlc_status.py` | `node .claude/skills/.../aidlc_status.mjs` |
| OpenAPI files in YAML | Needs the PyYAML package | Built in, for the YAML that OpenAPI files use. It stops at anything else |
| A knowledge profile of your own | `kb_<name>.py` | `kb_<name>.mjs` |
| The framework's own tests | Installed with the skills | Only in the framework's repository |

In this runbook, commands are written for Python. Read `node` for `python3`, and `.mjs` for `.py`. The commands inside your project
(`docs/aidlc/COMMANDS.md`, the skills) already say it the right way.
