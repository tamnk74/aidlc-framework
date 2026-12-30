---
title: Install a project
description: install.py install, its options, what it detects, and which files belong to the framework and which to you.
---

```sh
python3 ~/aidlc-framework/install.py install <project> [--profile NAME] [--name N] [--mode solo|team] [--ci] [--no-scaffold] [--no-guard] [--commit-hook] [--force] [--local]
```

`install` installs the latest release, which is the highest `vX.Y.Z` tag on GitHub, whether you run a clone or the downloaded
installer. It writes nothing when the releases cannot be read.

`install` refuses to run twice on the same project (it finds the manifest): use [`upgrade`](/aidlc-framework/install/upgrade/),
or `--force`.

| Option | What it does |
|---|---|
| `--ci` | Adds `.github/workflows/aidlc.yml` (doctor, config, instruction check, learned rules on the PR diff, pipeline check) and a pull request template |
| `--profile NAME` | Lays a profile's files over the core; see [Profiles](/aidlc-framework/install/profiles/). `install.py list` shows what is available |
| `--name N` | The product name, if the folder name is not it |
| `--mode solo\|team` | Writes `[project] mode`. `team` turns [strict mode](/aidlc-framework/gates/#strict-mode) on and reads G3 from the GitHub pull request; `solo`, the default, reads G3 from the signed review record when you name it. Without the option, G3 reads the pull request if the remote is on GitHub |
| `--no-guard` | Does not register the [guard](/aidlc-framework/operate/guard/) in `.claude/settings.json` |
| `--commit-hook` | Adds the [commit check](/aidlc-framework/operate/guard/#the-commit-check) to this clone |
| `--no-scaffold` | Installs the framework files only and writes no project files |
| `--ref REF` | Downloads that branch, tag or commit from GitHub and installs it; see [Install from GitHub](/aidlc-framework/install/from-github/) |
| `--local` | Installs the files of your clone as they are, released or not: to try a change, or with no network |
| `--force` | Replaces your own files where they clash with the framework's; otherwise they are kept and listed as `CONFLICT` |

## What it detects

The installer reads the project to fill in what it can, and you correct the rest in `/aidlc-adopt`:

- **Stack and commands.** Node (the package manager comes from the lockfile, the commands from `package.json`
  scripts), Python, Go, Rust or JVM. The commands go into `[commands]` in `aidlc/config.toml`; ones it could not
  find are left commented out.
- **Default branch.** `main` or `master` if either exists, otherwise the current branch.
- **Risk tiers.** CI workflows, Dockerfiles and compose files, migrations and infrastructure folders, secrets
  and authentication paths go on Tier 3 in `docs/aidlc/risk-tiers.md`. Docs and tests are Tier 1.
- **Who approves.** `[people]` starts with your git user name in every role.

## What it writes

There are two kinds of files, and they are treated differently.

| Kind | Examples | Owner |
|---|---|---|
| **Framework files** | `.claude/skills/{aidlc,design-hub}-*`, `.claude/agents/aidlc-*`, `.claude/commands/aidlc-*`, `.claude/hooks/aidlc_guard.py`, `docs/aidlc/{COMMANDS,README}.md` | The package. Each is recorded with a checksum in `aidlc/.framework-manifest.json`. |
| **Project files** | `aidlc/config.toml`, `aidlc/specs/`, `aidlc/knowledge/`, `docs/aidlc/risk-tiers.md` and the other records, the learned-rules library, `.github/` | You. Written once, at install, and never touched again. |
| **Managed block** | The part of `.claude/CLAUDE.md` between `<!-- aidlc-framework:begin -->` and `<!-- aidlc-framework:end -->` | The package. The rest of the file is yours. |
| **Hook entry** | One `PreToolUse` entry in `.claude/settings.json` that loads the guard | The package. Your other settings are kept. |

If `.claude/CLAUDE.md` does not exist, the installer creates it, with your detected commands and the managed
block. If it exists, the block is added at the end. Existing project files are kept and listed as notes.

`.gitignore` gets `aidlc/config.local.toml` and `__pycache__/`. Commit everything else, including the manifest.

A framework file that already exists and differs from ours is not overwritten (it is listed as `CONFLICT`)
unless you pass `--force`.

## What it checks

When it finishes, `install` runs `aidlc_config.py validate` and the framework doctor
(`aidlc_doctor.py --scope framework`) and prints `ok` or `FAIL` for each. Fix a FAIL before you go on.

## Next

Start Claude Code **in the project's folder** and run `/aidlc-adopt`; see [Adopt a project](/aidlc-framework/install/adopt/). The commands,
`CLAUDE.md` and the guard load only in a session started there. An agent that edits the project from another folder has none of them; the
[commit check](/aidlc-framework/operate/guard/#the-commit-check) still runs.

Keep formatters, linters and test runners out of `.claude/` and `aidlc/`, for example with `extend-exclude = [".claude", "aidlc"]` for Ruff or an
entry in `.prettierignore`. A tool that rewrites those files turns the next upgrade into a merge.
