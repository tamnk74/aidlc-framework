# AI-DLC framework

A spec-driven way of building software with Claude Code. Work moves through five phases (Analyze, Ideate, Develop,
Launch, Curate). People approve five gates (G1 to G5), and one ID thread runs from the first intent to production.
The AI prepares the work, and people decide. Rule R4 says no agent records an approval it did not hear.

This package installs the framework into any git project. It installs:

- 60 skills,
- 13 agents,
- 60 slash commands,
- standard-library Python checkers for each phase.

It keeps them up to date without overwriting what you changed.

## Install

You need Python 3.11+, git and Claude Code.

```bash
git clone <this repo> ~/aidlc-framework
python3 ~/aidlc-framework/install.py install /path/to/your/project --ci
```

The installer reads your project to fill in the parts it can:

- **Stack and commands:** Node (the package manager comes from the lockfile, the commands from `package.json` scripts), Python, Go, Rust or JVM.
- **Default branch.**
- **Risk tiers:** CI, Docker, migrations and infrastructure are put on Tier 3.

It then runs two checks: `aidlc_config.py validate` and the framework doctor. Both must pass.

| Option | What it does |
|---|---|
| `--ci` | Adds `.github/workflows/aidlc.yml` (doctor, config, instruction check, learned rules on the PR diff, pipeline check) and a pull request template |
| `--profile kestrel` | Adds `kestrel-verify`, Kestrel's Definition of Done; for Kestrel only |
| `--name N` | The product name, if the folder name is not it |
| `--no-scaffold` | Installs the framework files only; writes no project files |
| `--force` | Replaces your own files where they clash with ours (otherwise they are kept and listed as `CONFLICT`) |

Next, open the project in Claude Code and run:

1. `/aidlc-adopt`. The framework's examples come from the product it was built on, Kestrel, a local Kubernetes console. This command finds every Kestrel-specific word, path and check, then proposes the change for your project. You approve each file.
2. `/aidlc-new <your first intent>`. It starts a feature and picks the lane.
3. `/aidlc`. It shows where things stand and what comes next.

The full command list is `docs/aidlc/COMMANDS.md`. The rulebook is `.claude/skills/aidlc-workflow-status/references/framework.md`.

## What goes where

There are two kinds of files, and they are treated differently.

| Kind | Examples | Owner |
|---|---|---|
| **Framework files** | `.claude/skills/{aidlc,design-hub}-*`, `.claude/agents/aidlc-*`, `.claude/commands/aidlc-*`, `docs/aidlc/{COMMANDS,README}.md` | The package. Each is recorded with a checksum in `aidlc/.framework-manifest.json`. |
| **Project files** | `aidlc/config.toml`, `aidlc/specs/`, `aidlc/knowledge/`, `docs/aidlc/risk-tiers.md` and the other records, the learned-rules library, `.github/` | You. They are written once, at install, and never touched again. |
| **Managed block** | The part of `.claude/CLAUDE.md` between `<!-- aidlc-framework:begin -->` and `<!-- aidlc-framework:end -->` | The package. The rest of the file is yours. |

Commit all of them, including the manifest. Add `aidlc/config.local.toml` and `__pycache__/` to `.gitignore`; the installer does this for you.

## Upgrade

```bash
cd ~/aidlc-framework && git pull
python3 install.py upgrade /path/to/your/project --dry-run   # see what would change
python3 install.py upgrade /path/to/your/project
python3 install.py status  /path/to/your/project
```

For each framework file, `upgrade` does the following:

- **You have not edited it:** it is replaced with the new version.
- **You edited it, and the package changed it:** your file is kept, and the new version is written next to it as `<file>.new`. Merge the two, then delete the `.new` file. Each package change is offered once.
- **You deleted it:** it stays deleted. `--restore` brings it back.
- **The package no longer ships it:** it is removed, unless you edited it.
- **A file of yours sits at a path the package starts shipping:** your file is kept, and ours goes to `.new`.

`status` lists the files you edited, the files that are missing and the `.new` files still to merge. `--profile` switches profiles during an upgrade.

## Uninstall

```bash
python3 install.py uninstall /path/to/your/project [--keep-modified]
```

`uninstall` removes:

- every framework file (with `--keep-modified`, the files you edited are kept),
- their `.new` copies and bytecode caches,
- the managed block in `CLAUDE.md`,
- the manifest.

Your project files and specs stay.

## For maintainers: building the package

`framework/` and `profiles/` are not edited here. They are built from a Kestrel checkout, which is the one source of truth: the skills are developed and tested there, against a real product.

```bash
python3 tools/build.py                       # copy from $AIDLC_SOURCE or ~/workspace/kestrel
python3 tools/build.py --check               # fail if framework/ or profiles/ differ from the source
python3 tests/test_install.py                # installer tests on throwaway projects
```

What `tools/build.py` puts where:

| Destination | Contents |
|---|---|
| `framework/` | Every `aidlc-*` and `design-hub-*` skill, agent and command, plus `kestrel-route-contract`, whose checker the core docs cite. Each skill's `tests/` folder is included. |
| `profiles/kestrel/` | `kestrel-verify`. |
| Left out | Kestrel's own learned rules and their evals, and bytecode. |

`SOURCE.json` records the source commit and whether the source had uncommitted changes. Release a version only from a clean source.

To release, follow these steps:

1. Bump `VERSION`.
2. Add a `CHANGELOG.md` entry.
3. Run `build.py` and the tests.
4. Commit.
5. Tag `v<version>`.

## Limits

- **Claude Code only.** The skills, agents and commands are in Claude Code's `.claude/` layout.
- **Kestrel wording until you adopt.** Some prose and four checkers are still written for Kestrel's stack: `log_scan`, `doc_drift`, `aidlc_curate` and `smoke`. `/aidlc-adopt` lists every place.
- **Some checkers degrade.** They read Node and TypeScript layouts, so on another stack they report less.
- **One person.** The framework works when one person holds every role, but each gate is still asked for, one at a time.
