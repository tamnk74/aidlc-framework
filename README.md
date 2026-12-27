# AI-DLC framework

A spec-driven way of building software with Claude Code. Work moves through five phases (Analyze, Ideate, Develop,
Launch, Curate). People approve five gates (G1 to G5), and one ID thread runs from the first intent to production.
The AI prepares the work, and people decide. Rule R4 says no agent records an approval it did not hear.

Docs: https://tamnk74.github.io/aidlc-framework/

This package installs the framework into any git project. It installs:

- 72 skills,
- 13 agents,
- 74 slash commands,
- checkers for each phase, in Python or in Node.js, with no packages to install,
- a guard hook that stops an agent from pushing, tagging, or writing an approval you did not confirm.

It keeps them up to date without overwriting what you changed.

## Install

You need Python 3.11+ (or Node.js 22.13+, see below), git and Claude Code. A team on GitHub also needs the `gh` command line, signed in, so gate G3 can read reviews.

From the root of your project, without cloning anything (this repository is private, so `gh` must be signed in as someone who can read it):

```bash
gh api -H "Accept: application/vnd.github.raw" repos/tamnk74/aidlc-framework/contents/install.py | python3 - install . --ci
```

It downloads the package to a temporary folder, installs it and deletes the folder. Add `--ref <tag or commit>` to choose a version. Tokens,
offline installs and fixes: [Install from GitHub](runbook/src/content/docs/install/from-github.md).

**No Python in your project?** The Node.js version does the same with Node.js 22.13+: put `install.mjs` in place of `install.py`, and `node -` in
place of `python3 -`. A project that has the Python scripts changes over with `upgrade . --runtime node`. See
[The Node.js version](runbook/src/content/docs/install/node.md).

Or from a clone, for example to change the framework:

```bash
git clone git@github.com:tamnk74/aidlc-framework.git ~/aidlc-framework
python3 ~/aidlc-framework/install.py install /path/to/your/project --ci
```

Both ways install the latest release. To install your clone's own files, released or not, add `--local`.

The installer reads your project to fill in the parts it can:

- **Stack and commands:** Node (the package manager comes from the lockfile, the commands from `package.json` scripts), Python, Go, Rust or JVM.
- **Default branch.**
- **Risk tiers:** CI, Docker, migrations and infrastructure are put on Tier 3.

It then runs two checks: `aidlc_config.py validate` and the framework doctor. Both must pass.

| Option | What it does |
|---|---|
| `--ci` | Adds `.github/workflows/aidlc.yml` (doctor, config, instruction check, learned rules on the PR diff, pipeline check) and a pull request template |
| `--profile NAME` | Adds a profile's files over the core (see Profiles below); `install.py list` shows what is available |
| `--name N` | The product name, if the folder name is not it |
| `--no-guard` | Does not register the guard hook in `.claude/settings.json` |
| `--commit-hook` | Adds a git `commit-msg` hook to this clone: it says so when a commit has product code in no lane (`[develop] lane = "fail"` or strict mode makes it refuse). `upgrade --commit-hook` adds it later |
| `--runtime node` | Installs the Node.js scripts (`install.mjs` does so by default). With `upgrade`, switches a project; `--runtime python` goes back |
| `--no-scaffold` | Installs the framework files only; writes no project files |
| `--ref REF` | Downloads and installs that branch, tag or commit |
| `--force` | Replaces your own files where they clash with ours (otherwise they are kept and listed as `CONFLICT`) |

Next, open the project in Claude Code and run:

1. `/aidlc-adopt`. It lists what the project still has to tell the framework (commands, what a release is, who approves each gate, the safety rules, the paths a person must line-review, the optional checkers) and fills each in with you, one item at a time.
2. `/aidlc-new <your first intent>`. It starts a feature and picks the lane.
   For a whole product or something with several features, use `/aidlc-product <the idea>` first: market research, PRD, epics with user stories, roadmap.
3. `/aidlc-run <NNN>`. It does every step to the next gate and stops only for a round of questions or decisions.
   For a small, low-risk change use `/aidlc-fast <what you want>` instead: one page, one approval, then code to review.
4. `/aidlc`. It shows where things stand and what comes next.

The full command list is `docs/aidlc/COMMANDS.md`. The rulebook is `.claude/skills/aidlc-workflow-status/references/framework.md`.
Beside it, `principles.md` states what stays true whatever the change, `maturity.md` says how far a team has got and how to move up, and `capabilities.md` which skill covers which area in each phase.

## What goes where

There are two kinds of files, and they are treated differently.

| Kind | Examples | Owner |
|---|---|---|
| **Framework files** | `.claude/skills/{aidlc,design-hub}-*`, `.claude/agents/aidlc-*`, `.claude/commands/aidlc-*`, `.claude/hooks/aidlc_{guard,commit_msg}.py`, `docs/aidlc/{COMMANDS,README}.md` | The package. Each is recorded with a checksum in `aidlc/.framework-manifest.json`. |
| **Project files** | `aidlc/config.toml`, `aidlc/specs/`, `aidlc/knowledge/`, `docs/aidlc/risk-tiers.md` and the other records, the learned-rules library, `.github/` | You. They are written once, at install, and never touched again. |
| **Managed block** | The part of `.claude/CLAUDE.md` between `<!-- aidlc-framework:begin -->` and `<!-- aidlc-framework:end -->` | The package. The rest of the file is yours. |
| **Hook entry** | One `PreToolUse` entry in `.claude/settings.json` that loads the guard | The package. Your other settings are kept. |

Commit all of them, including the manifest. Add `aidlc/config.local.toml` and `__pycache__/` to `.gitignore`; the installer does this for you.

## Upgrade

Without a clone, run the install command with `upgrade . --dry-run`, then `upgrade .`, in place of `install . --ci`. With one:

```bash
cd ~/aidlc-framework && git pull                            # for the newest installer
python3 install.py upgrade /path/to/your/project --dry-run   # see what would change
python3 install.py upgrade /path/to/your/project
python3 install.py status  /path/to/your/project
```

`install` and `upgrade` install the latest release, from a clone too. `--ref` picks another branch, tag or commit, and `--local`
installs your clone's own files.

For each framework file, `upgrade` does the following:

- **You have not edited it:** it is replaced with the new version.
- **You edited it, and the package changed it:** your file is kept, and the new version is written next to it as `<file>.new`. Merge the two, then delete the `.new` file. Each package change is offered once.
- **You deleted it:** it stays deleted. `--restore` brings it back.
- **The package no longer ships it:** it is removed, unless you edited it.
- **A file of yours sits at a path the package starts shipping:** your file is kept, and ours goes to `.new`.

`status` says whether there is a newer release, and lists the files you edited, the files that are missing and the `.new` files still to merge. `--profile` switches profiles during an upgrade.

## Uninstall

```bash
python3 install.py uninstall /path/to/your/project [--keep-modified]
```

`uninstall` removes:

- every framework file (with `--keep-modified`, the files you edited are kept),
- their `.new` copies and bytecode caches,
- the managed block in `CLAUDE.md` and the guard's entry in `.claude/settings.json`,
- the manifest.

Your project files and specs stay.

## For maintainers

This repository is the source of the framework. `framework/` is the generic core, in the layout it is installed in
(`.claude/skills`, `.claude/agents`, `.claude/commands`, `docs/aidlc/`). `profiles/<name>/` holds files that are
laid over the core at install time, at the same relative paths, so a profile can add a skill or replace a core file.
`templates/` holds the project files the installer writes once.

The Python scripts are the source of both versions. `node/` and `install.mjs` are written from them by `python3 tools/to_node.py`, on top of one
hand-written library, `tools/node/aidlc_rt.mjs`. A test fails when they are out of date.

```bash
python3 tests/test_install.py     # installer tests, every framework suite from an installed copy, and the neutrality check
python3 tests/run_all.py --node   # the same suites, on the Node.js scripts
```

Rules for the core:

- **No product names.** The core names no product, stack or port, and `test_the_repository_names_no_product` fails if any file in this repository does. Anything specific to one product belongs in that product, or in a profile kept beside it.
- **Config, not constants.** A checker that needs a project fact (a usage file, a routes file, a token variable) reads it from an optional table in `aidlc/config.toml` and prints `skipped: <why>` when it is not set. It never passes silently.
- **Suites run from an installed copy.** They expect a project around them. Add new tests beside the skill they cover.

Profiles: `profiles/<name>/` is laid over the core at install time, at the same relative paths, so a profile can add a
skill or replace a core file. An optional `config.append.toml` in it is appended to the `aidlc/config.toml` the
installer writes (for example a `[contract]` table that switches on a profile's extra contract check; the G2 gate
runs the `scripts/contract_check.py` of each skill listed there). None ships today: the core is the framework, and a
product's own checks belong in that product's repository or in a profile kept beside it.

To change the framework or release a version, follow [CONTRIBUTING.md](CONTRIBUTING.md).

## Limits

- **Claude Code only.** The skills, agents and commands are in Claude Code's `.claude/` layout.
- **Some checks need configuring.** The smoke test, the docs-drift check and the log scan skip, with a note, until `aidlc/config.toml` tells them what to read. `/aidlc-adopt` lists them.
- **The guard is not a sandbox.** It reads the text of a command, so a script that pushes gets past it. Keep branch protection on the server.
- **Instructions and the guard load only in a session started in the project.** An agent started in another folder that edits this project sees neither. `--commit-hook` and CI still catch its commits.
- **One person.** Set `[review] source = "record"`: nobody else can approve your pull request. The framework works when one person holds every role, but each gate is still asked for, one at a time.
