---
title: Profiles
description: Lay extra files and contract checks over the core framework at install time.
---

The core framework (profile `generic`) names no product, stack or port. A **profile** is a folder
`profiles/<name>/` in the framework repository whose files are laid over the core at install time, at the same
relative paths. A profile can add a skill, or replace a core file.

```sh
python3 install.py list                                   # the available profiles and their file counts
python3 install.py install <project> --profile NAME
python3 install.py upgrade <project> --profile NAME --local   # switch profile
```

A profile that you keep in your clone is in no release, so install and upgrade such a project with `--local`. Without it, both
stop and change nothing.

Profile files are framework files like any other: they are in the manifest, and `upgrade` treats them the same
way. The profile used is recorded in the manifest and shown by `status`.

## `config.append.toml`

An optional `config.append.toml` in the profile folder is appended to the `aidlc/config.toml` the installer
writes. It is not installed itself. Use it for a table that switches on the profile's extra checks, for example:

```toml
[contract]
checks = ["my-contract-skill"]
```

## `[contract] checks`

At the G2 gate, `aidlc_gate.py` runs the `scripts/contract_check.py` of each skill named in `[contract] checks`,
on each unit's contract. This is how a profile adds a contract rule without changing the core. `/aidlc-contract`
runs `openapi_check.py` and, when the profile provides one, that check too.

## Writing one

- Put a file at the path where it should land in the project, for example
  `profiles/<name>/.claude/skills/<skill>/SKILL.md`.
- A product's own checks belong in that product's repository, or in a profile kept beside the framework.
- A checker that needs a project fact should read it from an optional table in `aidlc/config.toml` and print
  `skipped: <why>` when it is not set.
